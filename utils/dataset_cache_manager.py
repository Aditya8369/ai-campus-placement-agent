import copy
import json
import logging
import os
import threading
import time
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class DatasetCacheError(Exception):
    """Raised when dataset cache lookup or benchmark inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class MtimeAwareLRUDatasetCache:
    """
    Thread-safe (`threading.RLock`), mtime-aware LRU cache for parsed JSON datasets.

    Entries are keyed by `(resolved_path, file_mtime_ns)` so disk modifications
    invalidate stale entries automatically on the next read while unchanged files
    are served from memory in O(1) time.
    """

    def __init__(self, max_entries: int = 32, return_deep_copy: bool = True) -> None:
        if int(max_entries) < 1:
            raise DatasetCacheError("max_entries must be at least 1.")
        self._max_entries = int(max_entries)
        self._return_deep_copy = bool(return_deep_copy)
        self._lock = threading.RLock()

        # Maps `(resolved_path, mtime_ns)` -> metadata & parsed payload
        self._entries: OrderedDict[Tuple[str, int], Dict[str, Any]] = OrderedDict()
        # Maps `resolved_path` -> active `mtime_ns` for instant stale-version cleanup
        self._active_mtime_by_path: Dict[str, int] = {}

        # Telemetry counters
        self._hits = 0
        self._misses = 0
        self._stale_invalidations = 0
        self._evictions = 0

    @property
    def max_entries(self) -> int:
        return self._max_entries

    def get_json_dataset(self, file_path: str | Path) -> Any:
        target = Path(file_path).resolve()
        if not target.exists() or not target.is_file():
            raise DatasetCacheError(
                f"Dataset file not found at '{target}'.",
                status_code=404,
            )

        try:
            stat_res = target.stat()
        except OSError as exc:
            raise DatasetCacheError(
                f"Unable to stat dataset '{target}': {exc}",
                status_code=500,
            ) from exc

        resolved_str = str(target)
        mtime_ns = int(stat_res.st_mtime_ns)
        cache_key = (resolved_str, mtime_ns)

        with self._lock:
            existing = self._entries.get(cache_key)
            if existing is not None:
                self._entries.move_to_end(cache_key, last=True)
                self._hits += 1
                existing["hit_count"] += 1
                existing["last_accessed_epoch"] = round(time.time(), 3)
                payload = existing["payload"]
                return copy.deepcopy(payload) if self._return_deep_copy else payload

            # Check if an older mtime entry exists for this resolved_path
            prev_mtime = self._active_mtime_by_path.get(resolved_str)
            if prev_mtime is not None and prev_mtime != mtime_ns:
                old_key = (resolved_str, prev_mtime)
                if old_key in self._entries:
                    del self._entries[old_key]
                    self._stale_invalidations += 1

            self._misses += 1

        # Parse JSON from disk outside the lock, then insert atomically
        t0 = time.perf_counter()
        try:
            raw_text = target.read_text(encoding="utf-8")
            parsed_payload = json.loads(raw_text)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DatasetCacheError(
                f"Failed to parse JSON dataset '{target.name}': {exc}",
                status_code=400,
            ) from exc
        parse_ms = round((time.perf_counter() - t0) * 1000.0, 4)

        with self._lock:
            # Re-check in case another thread populated the exact `(resolved_str, mtime_ns)` concurrently
            concurrent_entry = self._entries.get(cache_key)
            if concurrent_entry is not None:
                self._entries.move_to_end(cache_key, last=True)
                concurrent_entry["hit_count"] += 1
                payload = concurrent_entry["payload"]
                return copy.deepcopy(payload) if self._return_deep_copy else payload

            # Evict any remaining older mtime for the same path
            prev_mtime = self._active_mtime_by_path.get(resolved_str)
            if prev_mtime is not None and prev_mtime != mtime_ns:
                old_key = (resolved_str, prev_mtime)
                if old_key in self._entries:
                    del self._entries[old_key]
                    self._stale_invalidations += 1

            # Evict least-recently-used entry if at capacity
            while len(self._entries) >= self._max_entries:
                evicted_key, _ = self._entries.popitem(last=False)
                evicted_path, evicted_mtime = evicted_key
                if self._active_mtime_by_path.get(evicted_path) == evicted_mtime:
                    del self._active_mtime_by_path[evicted_path]
                self._evictions += 1

            self._entries[cache_key] = {
                "file_name": target.name,
                "resolved_path": resolved_str,
                "mtime_ns": mtime_ns,
                "file_size_bytes": int(stat_res.st_size),
                "cold_parse_ms": parse_ms,
                "hit_count": 0,
                "last_accessed_epoch": round(time.time(), 3),
                "payload": parsed_payload,
            }
            self._active_mtime_by_path[resolved_str] = mtime_ns

            return copy.deepcopy(parsed_payload) if self._return_deep_copy else parsed_payload

    def invalidate_path(self, file_path: str | Path) -> bool:
        resolved_str = str(Path(file_path).resolve())
        with self._lock:
            prev_mtime = self._active_mtime_by_path.pop(resolved_str, None)
            if prev_mtime is None:
                return False
            removed = self._entries.pop((resolved_str, prev_mtime), None)
            if removed is not None:
                self._stale_invalidations += 1
                return True
            return False

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._active_mtime_by_path.clear()

    def reset_telemetry(self) -> None:
        with self._lock:
            self._hits = 0
            self._misses = 0
            self._stale_invalidations = 0
            self._evictions = 0
            for meta in self._entries.values():
                meta["hit_count"] = 0

    def get_stats(self) -> Dict[str, Any]:
        with self._lock:
            total_requests = self._hits + self._misses
            hit_ratio_pct = (
                round((self._hits / total_requests) * 100.0, 2)
                if total_requests > 0
                else 0.0
            )
            entries_snapshot: List[Dict[str, Any]] = []
            # Most-recently-used first for UI display
            for (resolved_str, mtime_ns), meta in reversed(list(self._entries.items())):
                entries_snapshot.append(
                    {
                        "file_name": meta["file_name"],
                        "resolved_path": resolved_str,
                        "mtime_ns": mtime_ns,
                        "file_size_bytes": meta["file_size_bytes"],
                        "cold_parse_ms": meta["cold_parse_ms"],
                        "hit_count": meta["hit_count"],
                    }
                )

            return {
                "max_entries": self._max_entries,
                "current_entries": len(self._entries),
                "hits": self._hits,
                "misses": self._misses,
                "total_requests": total_requests,
                "hit_ratio_pct": hit_ratio_pct,
                "stale_invalidations": self._stale_invalidations,
                "evictions": self._evictions,
                "entries": entries_snapshot,
            }


_DEFAULT_DATASET_CACHE = MtimeAwareLRUDatasetCache(max_entries=128, return_deep_copy=True)
_CACHE_RELOAD_CALLBACKS: List[Callable[[], Any]] = []


@lru_cache(maxsize=128)
def _load_json_once_cached(resolved_path: str) -> Any:
    """Read and parse a JSON data file once per cache lifecycle using lru_cache (#2000)."""
    target = Path(resolved_path)
    if not target.exists() or not target.is_file():
        raise DatasetCacheError(
            f"Dataset file not found at '{target.name}' ({target}).",
            status_code=404,
        )
    try:
        with open(resolved_path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DatasetCacheError(
            f"Invalid JSON in data file '{target.name}': {exc}",
            status_code=400,
        ) from exc


def load_cached_json(file_path: str | Path, *, copy_result: bool = False) -> Any:
    """
    Return parsed contents of a static JSON data file using `functools.lru_cache` (#2000).
    Repeated calls reuse the cached object without re-reading or re-parsing disk files
    until `reload_json_data_caches()` is invoked.
    """
    resolved_str = str(Path(file_path).resolve())
    data = _load_json_once_cached(resolved_str)
    return copy.deepcopy(data) if copy_result else data


def register_cache_clear_callback(callback: Callable[[], Any]) -> None:
    """Register an auxiliary cache-clearing hook invoked by `reload_json_data_caches()`."""
    if callable(callback) and callback not in _CACHE_RELOAD_CALLBACKS:
        _CACHE_RELOAD_CALLBACKS.append(callback)


def get_json_cache_info() -> Dict[str, Any]:
    """Return combined `lru_cache` and `MtimeAwareLRUDatasetCache` statistics."""
    info = _load_json_once_cached.cache_info()
    return {
        "lru_cache": {
            "hits": info.hits,
            "misses": info.misses,
            "maxsize": info.maxsize,
            "currsize": info.currsize,
        },
        "mtime_cache": _DEFAULT_DATASET_CACHE.get_stats(),
    }


def validate_json_data_files(
    data_dir: Optional[str | Path] = None,
    *,
    raise_on_error: bool = False,
) -> Dict[str, Any]:
    """
    Validate and warm-load all JSON data files under `data/` at startup (#2000).
    Reports invalid JSON files with exact file names in logs and return summary.
    """
    if data_dir is not None:
        base_dir = Path(data_dir)
    else:
        default_local = Path(__file__).resolve().parent.parent / "data"
        base_dir = default_local if default_local.exists() else Path("data")

    if not base_dir.exists() or not base_dir.is_dir():
        return {
            "valid": True,
            "data_dir": str(base_dir),
            "checked_count": 0,
            "valid_count": 0,
            "invalid_files": [],
        }

    json_files = sorted(p for p in base_dir.rglob("*.json") if p.is_file())
    invalid_files: List[Dict[str, str]] = []
    valid_count = 0

    for fpath in json_files:
        try:
            load_cached_json(fpath)
            valid_count += 1
        except Exception as exc:
            rel_name = str(fpath.relative_to(base_dir))
            logger.error("Invalid JSON data file '%s': %s", rel_name, exc)
            invalid_files.append(
                {
                    "file_name": fpath.name,
                    "relative_path": rel_name,
                    "path": str(fpath),
                    "error": str(exc),
                }
            )

    summary = {
        "valid": len(invalid_files) == 0,
        "data_dir": str(base_dir),
        "checked_count": len(json_files),
        "valid_count": valid_count,
        "invalid_files": invalid_files,
    }
    if raise_on_error and invalid_files:
        bad_names = ", ".join(item["file_name"] for item in invalid_files)
        raise DatasetCacheError(
            f"Invalid JSON data file(s) detected: {bad_names}",
            status_code=500,
        )
    return summary


def reload_json_data_caches(data_dir: Optional[str | Path] = None) -> Dict[str, Any]:
    """
    Clear all in-memory JSON data caches and re-validate data files (#2000).
    Exposed via admin action (`POST /api/admin/cache/reload-data`).
    """
    before = _load_json_once_cached.cache_info()
    _load_json_once_cached.cache_clear()
    _DEFAULT_DATASET_CACHE.clear()
    _DEFAULT_DATASET_CACHE.reset_telemetry()

    cleared_callbacks: List[str] = []
    for cb in list(_CACHE_RELOAD_CALLBACKS):
        try:
            cb()
            cleared_callbacks.append(getattr(cb, "__name__", str(cb)))
        except Exception as exc:
            logger.warning("Auxiliary cache reload callback failed: %s", exc)

    try:
        from utils.skill_alias_service import reload_skill_aliases

        reload_skill_aliases()
        cleared_callbacks.append("reload_skill_aliases")
    except Exception:
        pass

    validation = validate_json_data_files(data_dir=data_dir, raise_on_error=False)
    return {
        "reloaded": True,
        "previous_lru_entries": before.currsize,
        "cleared_callbacks": cleared_callbacks,
        "validation": validation,
        "cache_info": get_json_cache_info(),
    }


def get_default_dataset_cache() -> MtimeAwareLRUDatasetCache:
    return _DEFAULT_DATASET_CACHE


def cached_load_json_dataset(file_path: str | Path) -> Any:
    return _DEFAULT_DATASET_CACHE.get_json_dataset(file_path)


def list_available_data_json_files(data_dir: Optional[str | Path] = None) -> List[Path]:
    base_dir = Path(data_dir) if data_dir is not None else Path("data")
    if not base_dir.exists() or not base_dir.is_dir():
        return []
    return sorted(p for p in base_dir.glob("*.json") if p.is_file())


def benchmark_cold_vs_warm_reads(
    data_dir: Optional[str | Path] = None,
    iterations: int = 50,
    cache: Optional[MtimeAwareLRUDatasetCache] = None,
) -> Dict[str, Any]:
    """
    Benchmarks uncached disk read + `json.loads()` latency (Cold) against
    `MtimeAwareLRUDatasetCache.get_json_dataset()` latency (Warm) across all
    `data/*.json` files in `data_dir`.
    """
    try:
        iters = int(iterations)
    except (TypeError, ValueError) as exc:
        raise DatasetCacheError("iterations must be an integer between 1 and 500.") from exc

    if not (1 <= iters <= 500):
        raise DatasetCacheError("iterations must be between 1 and 500.")

    target_cache = cache or _DEFAULT_DATASET_CACHE
    files = list_available_data_json_files(data_dir=data_dir)
    if not files:
        raise DatasetCacheError(
            "No JSON dataset files found in the target `data/` directory to benchmark.",
            status_code=404,
        )

    per_file_results: List[Dict[str, Any]] = []
    total_cold_ms = 0.0
    total_warm_ms = 0.0

    for fpath in files:
        # 1. Measure Cold uncached disk read + JSON parse
        t_cold_start = time.perf_counter()
        for _ in range(iters):
            raw = fpath.read_text(encoding="utf-8")
            _ = json.loads(raw)
        cold_total = (time.perf_counter() - t_cold_start) * 1000.0
        cold_avg_ms = cold_total / iters

        # Prime cache entry once, then measure Warm LRU cache hits
        target_cache.invalidate_path(fpath)
        _ = target_cache.get_json_dataset(fpath)

        t_warm_start = time.perf_counter()
        for _ in range(iters):
            _ = target_cache.get_json_dataset(fpath)
        warm_total = (time.perf_counter() - t_warm_start) * 1000.0
        warm_avg_ms = warm_total / iters

        speedup = round(cold_avg_ms / max(warm_avg_ms, 1e-6), 2)
        total_cold_ms += cold_avg_ms
        total_warm_ms += warm_avg_ms

        per_file_results.append(
            {
                "file_name": fpath.name,
                "size_bytes": int(fpath.stat().st_size),
                "iterations": iters,
                "cold_avg_ms": round(cold_avg_ms, 4),
                "warm_avg_ms": round(warm_avg_ms, 4),
                "speedup_factor": speedup,
            }
        )

    overall_speedup = round(total_cold_ms / max(total_warm_ms, 1e-6), 2)

    return {
        "files_benchmarked": len(per_file_results),
        "iterations_per_file": iters,
        "aggregate_cold_avg_ms": round(total_cold_ms, 4),
        "aggregate_warm_avg_ms": round(total_warm_ms, 4),
        "overall_speedup_factor": overall_speedup,
        "files": per_file_results,
        "cache_stats": target_cache.get_stats(),
    }
