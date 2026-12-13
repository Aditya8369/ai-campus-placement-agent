"""Opt-in, aggregate-only anonymous feature usage counters."""

from __future__ import annotations

import json
from pathlib import Path
import threading
from typing import Any, Dict, FrozenSet, Optional


DEFAULT_COUNTERS_PATH = Path(__file__).resolve().parent.parent / "data" / "usage_counters.json"

# Strict allowlist of feature event names; arbitrary strings are never stored.
ALLOWED_FEATURE_EVENTS: FrozenSet[str] = frozenset({
    "resume_analysis",
    "demo_mode",
    "ats_score",
    "job_match",
    "skill_gap",
    "learning_roadmap",
    "mock_interview",
    "coding_practice",
    "aptitude_test",
    "gd_practice",
    "cover_letter",
    "linkedin_analyzer",
    "github_analyzer",
    "export_report",
})

_LOCK = threading.Lock()


def _read_store(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {"version": 1, "consent_enabled": False, "counts": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"version": 1, "consent_enabled": False, "counts": {}}
        counts = data.get("counts")
        if not isinstance(counts, dict):
            counts = {}
        clean_counts = {
            str(k): int(v)
            for k, v in counts.items()
            if str(k) in ALLOWED_FEATURE_EVENTS and isinstance(v, int) and v >= 0
        }
        return {
            "version": 1,
            "consent_enabled": bool(data.get("consent_enabled", False)),
            "counts": clean_counts,
        }
    except Exception:
        return {"version": 1, "consent_enabled": False, "counts": {}}


def _write_store(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def has_usage_consent(*, store_path: Optional[Path] = None) -> bool:
    """Return whether anonymous usage counting is currently enabled (off by default)."""
    path = Path(store_path) if store_path else DEFAULT_COUNTERS_PATH
    with _LOCK:
        return _read_store(path)["consent_enabled"]


def set_usage_consent(
    granted: bool,
    *,
    store_path: Optional[Path] = None,
) -> bool:
    """Enable or withdraw consent for anonymous feature usage counters."""
    path = Path(store_path) if store_path else DEFAULT_COUNTERS_PATH
    with _LOCK:
        store = _read_store(path)
        store["consent_enabled"] = bool(granted)
        _write_store(path, store)
        return store["consent_enabled"]


def record_feature_usage(
    feature_event: str,
    *,
    store_path: Optional[Path] = None,
    consent_granted: Optional[bool] = None,
    **_ignored_metadata: Any,
) -> bool:
    """
    Increment the aggregate counter for ``feature_event`` only when consent is granted.

    Rejects any event name not in ``ALLOWED_FEATURE_EVENTS`` and ignores all extra
    arguments so resume content, names, IPs, or identifiers can never reach storage.
    """
    event_key = (feature_event or "").strip().lower()
    if event_key not in ALLOWED_FEATURE_EVENTS:
        return False

    path = Path(store_path) if store_path else DEFAULT_COUNTERS_PATH
    with _LOCK:
        store = _read_store(path)
        is_allowed = store["consent_enabled"] if consent_granted is None else bool(consent_granted)
        if not is_allowed:
            return False

        counts = store.setdefault("counts", {})
        counts[event_key] = int(counts.get(event_key, 0)) + 1
        _write_store(path, store)
        return True


def get_aggregated_counts(*, store_path: Optional[Path] = None) -> Dict[str, int]:
    """Return a copy of the locally stored aggregate feature counts."""
    path = Path(store_path) if store_path else DEFAULT_COUNTERS_PATH
    with _LOCK:
        return dict(_read_store(path)["counts"])


def format_usage_report(*, store_path: Optional[Path] = None) -> str:
    """Format a human-readable summary of aggregated feature counts for maintainers."""
    counts = get_aggregated_counts(store_path=store_path)
    if not counts:
        return "No anonymous feature usage counts recorded yet."
    lines = ["Feature Event                  | Count", "-------------------------------+------"]
    for event_name, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"{event_name.ljust(30)} | {count}")
    return "\n".join(lines)
