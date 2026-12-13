"""
Application Form Deduplication Guard (utils/application_dedup_guard.py)
=======================================================================
Prevents duplicate job application records when a student submits or double-clicks
the application form repeatedly, using normalized (student_id, company, role)
fingerprinting and idempotency-key replay within a configurable time window (#1607).
"""

import hashlib
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


class DuplicateApplicationGuard:
    """
    Thread-safe guard that detects repeated form submissions by either
    explicit idempotency key or normalized `(student_id, company, role)` key.
    """

    def __init__(self, dedup_window_seconds: int = 300) -> None:
        self.dedup_window_seconds = dedup_window_seconds
        self._lock = threading.Lock()
        self._records_by_id: Dict[str, Dict[str, Any]] = {}
        self._by_idempotency_key: Dict[str, str] = {}
        self._by_fingerprint: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def build_fingerprint(student_id: str, company: str, role: str) -> str:
        norm = f"{student_id.strip().lower()}::{company.strip().lower()}::{role.strip().lower()}"
        return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:24]

    def submit_application(
        self,
        student_id: str,
        company: str,
        role: str,
        stage: str = "Applied",
        notes: str = "",
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Creates a new application record or returns the existing record if
        this submission is a duplicate within `dedup_window_seconds`.
        """
        if not student_id or not company or not role:
            return {
                "success": False,
                "created": False,
                "error": "student_id, company, and role are required.",
            }

        now = time.time()
        fp = self.build_fingerprint(student_id, company, role)
        idem = f"{student_id}:{idempotency_key.strip()}" if idempotency_key and idempotency_key.strip() else None

        with self._lock:
            if idem and idem in self._by_idempotency_key:
                existing_id = self._by_idempotency_key[idem]
                existing = self._records_by_id[existing_id]
                return {
                    "success": True,
                    "created": False,
                    "deduplicated": True,
                    "reason": "idempotency_key",
                    "application": dict(existing),
                    "message": "Duplicate submission ignored; returning existing application record.",
                }

            fp_entry = self._by_fingerprint.get(fp)
            if fp_entry and (now - fp_entry["timestamp"]) < self.dedup_window_seconds:
                existing = self._records_by_id[fp_entry["record_id"]]
                return {
                    "success": True,
                    "created": False,
                    "deduplicated": True,
                    "reason": "matching_company_and_role",
                    "application": dict(existing),
                    "message": (
                        f"An application for {company.strip()} ({role.strip()}) was already "
                        "submitted recently; duplicate record prevented."
                    ),
                }

            record_id = f"app_{uuid.uuid4().hex[:12]}"
            record = {
                "id": record_id,
                "student_id": student_id.strip(),
                "company": company.strip(),
                "role": role.strip(),
                "stage": stage.strip() or "Applied",
                "notes": notes.strip(),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            self._records_by_id[record_id] = record
            self._by_fingerprint[fp] = {"record_id": record_id, "timestamp": now}
            if idem:
                self._by_idempotency_key[idem] = record_id

            return {
                "success": True,
                "created": True,
                "deduplicated": False,
                "application": dict(record),
                "message": "Application created successfully.",
            }

    def list_applications(self, student_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                dict(r) for r in self._records_by_id.values()
                if r["student_id"] == student_id.strip()
            ]

    def reset(self) -> None:
        with self._lock:
            self._records_by_id.clear()
            self._by_idempotency_key.clear()
            self._by_fingerprint.clear()
