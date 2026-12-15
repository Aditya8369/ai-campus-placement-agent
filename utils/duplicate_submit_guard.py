"""In-flight submission guard to prevent duplicate resume analysis on double-click.

Tracks active (user_id, submission_key) pairs while an analysis is running so
accidental double-clicks or rapid repeated submissions are either rejected
cleanly or coalesced onto the in-flight request.
"""

from __future__ import annotations

import hashlib
import threading
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple


@dataclass(frozen=True)
class InFlightSubmission:
    """Represents an active resume analysis request."""

    request_id: str
    user_id: str
    submission_key: str
    started_at: float

    def to_dict(self) -> Dict[str, Any]:
        """Serialize in-flight submission metadata."""
        return {
            "request_id": self.request_id,
            "user_id": self.user_id,
            "submission_key": self.submission_key,
            "started_at": self.started_at,
        }


class DuplicateSubmitGuard:
    """Thread-safe guard preventing concurrent duplicate analysis submissions."""

    def __init__(self, stale_timeout_seconds: int = 300) -> None:
        self._stale_timeout = max(1, int(stale_timeout_seconds))
        self._lock = threading.Lock()
        self._active: Dict[Tuple[str, str], InFlightSubmission] = {}

    @staticmethod
    def build_submission_key(resume_text: str, role: str = "", company: str = "") -> str:
        """Compute a deterministic key for the submitted resume + target role/company."""
        raw = f"{(resume_text or '').strip()}|{(role or '').strip().lower()}|{(company or '').strip().lower()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def _evict_stale(self, now: float) -> None:
        stale_keys = [
            key
            for key, sub in self._active.items()
            if (now - sub.started_at) > self._stale_timeout
        ]
        for key in stale_keys:
            del self._active[key]

    def acquire(
        self,
        user_id: str,
        submission_key: str,
        request_id: str,
    ) -> Tuple[bool, InFlightSubmission]:
        """Try to register an in-flight submission.

        Returns (acquired, submission):
        - acquired=True: caller owns the in-flight slot and should proceed.
        - acquired=False: a duplicate submission is already running; caller should
          return the existing `submission.request_id` instead of starting another run.
        """
        uid = str(user_id)
        key = (uid, str(submission_key))
        now = time.time()

        with self._lock:
            self._evict_stale(now)
            existing = self._active.get(key)
            if existing is not None:
                return False, existing

            sub = InFlightSubmission(
                request_id=str(request_id),
                user_id=uid,
                submission_key=str(submission_key),
                started_at=now,
            )
            self._active[key] = sub
            return True, sub

    def release(self, user_id: str, submission_key: str, request_id: Optional[str] = None) -> bool:
        """Release an in-flight submission slot when processing finishes or fails."""
        key = (str(user_id), str(submission_key))
        with self._lock:
            existing = self._active.get(key)
            if existing is None:
                return False
            if request_id is not None and existing.request_id != str(request_id):
                return False
            del self._active[key]
            return True

    def is_in_flight(self, user_id: str, submission_key: str) -> bool:
        """Return True if a matching submission is currently active."""
        now = time.time()
        with self._lock:
            self._evict_stale(now)
            return (str(user_id), str(submission_key)) in self._active
