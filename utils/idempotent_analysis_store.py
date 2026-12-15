"""Idempotent analysis retry store to prevent duplicate runs after lost responses.

When a client connection drops after the server has started or completed an
analysis, retrying with the same request identifier returns the existing
record instead of creating duplicate history entries or calling the AI provider
a second time.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, Tuple


DEFAULT_TTL_SECONDS = 3600


@dataclass
class IdempotentAnalysisRecord:
    """Stored outcome or in-flight state for a single request identifier."""

    request_id: str
    user_id: str
    payload_hash: str
    status: str  # "in_progress", "completed", "failed"
    created_at: float
    updated_at: float
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    hit_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Serialize record metadata and result for API responses."""
        return {
            "request_id": self.request_id,
            "user_id": self.user_id,
            "status": self.status,
            "result": self.result,
            "error": self.error,
            "hit_count": self.hit_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class IdempotencyConflictError(ValueError):
    """Raised when the same request_id is reused with a different payload."""


class IdempotentAnalysisStore:
    """Thread-safe in-memory idempotency registry with TTL expiration."""

    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> None:
        self._ttl_seconds = max(1, int(ttl_seconds))
        self._lock = threading.Lock()
        self._records: Dict[Tuple[str, str], IdempotentAnalysisRecord] = {}

    @staticmethod
    def compute_payload_hash(payload: Dict[str, Any]) -> str:
        """Compute a deterministic SHA-256 hash of the request payload."""
        canonical = json.dumps(payload or {}, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _purge_expired(self, now: float) -> None:
        """Remove records older than the configured TTL."""
        expired_keys = [
            key
            for key, rec in self._records.items()
            if (now - rec.updated_at) > self._ttl_seconds
        ]
        for key in expired_keys:
            del self._records[key]

    def get_record(self, user_id: str, request_id: str) -> Optional[IdempotentAnalysisRecord]:
        """Fetch an existing non-expired record for (user_id, request_id)."""
        if not request_id:
            return None
        now = time.time()
        with self._lock:
            self._purge_expired(now)
            return self._records.get((str(user_id), str(request_id)))

    def begin_or_replay(
        self,
        user_id: str,
        request_id: str,
        payload: Dict[str, Any],
    ) -> Tuple[bool, IdempotentAnalysisRecord]:
        """Start a new tracked request or return an existing one for replay.

        Returns (is_new, record):
        - is_new=True means the caller should execute the analysis and then
          call mark_completed() or mark_failed().
        - is_new=False means a matching request_id already exists; the caller
          should return the stored result/status without re-running the AI call.
        """
        if not request_id or not str(request_id).strip():
            raise ValueError("request_id must be a non-empty string.")

        uid = str(user_id)
        rid = str(request_id).strip()
        payload_hash = self.compute_payload_hash(payload)
        now = time.time()

        with self._lock:
            self._purge_expired(now)
            key = (uid, rid)
            existing = self._records.get(key)
            if existing is not None:
                if existing.payload_hash != payload_hash:
                    raise IdempotencyConflictError(
                        f"Request ID '{rid}' was already used with different analysis parameters."
                    )
                existing.hit_count += 1
                existing.updated_at = now
                return False, existing

            record = IdempotentAnalysisRecord(
                request_id=rid,
                user_id=uid,
                payload_hash=payload_hash,
                status="in_progress",
                created_at=now,
                updated_at=now,
            )
            self._records[key] = record
            return True, record

    def mark_completed(
        self,
        user_id: str,
        request_id: str,
        result: Dict[str, Any],
    ) -> IdempotentAnalysisRecord:
        """Store the completed analysis result for future idempotent retries."""
        now = time.time()
        with self._lock:
            key = (str(user_id), str(request_id).strip())
            record = self._records.get(key)
            if record is None:
                raise KeyError(f"Unknown request_id '{request_id}' for user '{user_id}'.")
            record.status = "completed"
            record.result = dict(result or {})
            record.error = None
            record.updated_at = now
            return record

    def mark_failed(
        self,
        user_id: str,
        request_id: str,
        error_message: str,
    ) -> IdempotentAnalysisRecord:
        """Record a failure so callers can inspect or clear the failed attempt."""
        now = time.time()
        with self._lock:
            key = (str(user_id), str(request_id).strip())
            record = self._records.get(key)
            if record is None:
                raise KeyError(f"Unknown request_id '{request_id}' for user '{user_id}'.")
            record.status = "failed"
            record.error = str(error_message)
            record.updated_at = now
            return record

    def clear_record(self, user_id: str, request_id: str) -> bool:
        """Remove a specific record (for example, to allow a fresh retry after failure)."""
        with self._lock:
            key = (str(user_id), str(request_id).strip())
            return self._records.pop(key, None) is not None

    def execute_idempotent(
        self,
        user_id: str,
        request_id: str,
        payload: Dict[str, Any],
        runner: Callable[[], Dict[str, Any]],
    ) -> Tuple[Dict[str, Any], bool]:
        """Execute `runner` at most once per (user_id, request_id) and return (result, replayed)."""
        is_new, record = self.begin_or_replay(user_id, request_id, payload)
        if not is_new:
            if record.status == "completed" and record.result is not None:
                return dict(record.result), True
            return {"status": record.status, "request_id": record.request_id, "error": record.error}, True

        try:
            result = runner()
        except Exception as exc:
            self.mark_failed(user_id, request_id, str(exc))
            raise

        self.mark_completed(user_id, request_id, result)
        return dict(result), False

    def purge_user_records(self, user_id: str) -> int:
        """Delete all tracked idempotency records belonging to a specific user."""
        uid = str(user_id)
        with self._lock:
            keys = [k for k in self._records if k[0] == uid]
            for key in keys:
                del self._records[key]
            return len(keys)

    def get_stats(self) -> Dict[str, int]:
        """Return counts of active records grouped by status."""
        now = time.time()
        with self._lock:
            self._purge_expired(now)
            stats = {"total": 0, "in_progress": 0, "completed": 0, "failed": 0}
            for rec in self._records.values():
                stats["total"] += 1
                if rec.status in stats:
                    stats[rec.status] += 1
            return stats
