"""
Analysis History Delete Confirmation Guard (utils/analysis_delete_confirmation.py)
================================================================================
Generates a scoped, single-use confirmation token bound to `(student_id,
analysis_id)` and displays the exact selected record summary (role, company,
score, date) so students cannot accidentally delete the wrong history record (#1592).
"""

import hmac
import hashlib
import secrets
import threading
import time
from typing import Any, Dict, Optional


class AnalysisDeleteConfirmationService:
    """Issues and verifies record-bound confirmation tokens for history deletion."""

    def __init__(self, ttl_seconds: int = 300) -> None:
        self.ttl_seconds = ttl_seconds
        self._secret = secrets.token_bytes(32)
        self._lock = threading.Lock()
        self._pending: Dict[str, Dict[str, Any]] = {}

    def _sign(self, student_id: str, analysis_id: str, nonce: str) -> str:
        msg = f"{student_id}::{analysis_id}::{nonce}".encode("utf-8")
        return hmac.new(self._secret, msg, hashlib.sha256).hexdigest()

    def request_delete_confirmation(
        self,
        student_id: str,
        analysis_record: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Prepares a confirmation prompt showing the exact selected analysis
        details and a record-bound confirmation token.
        """
        analysis_id = str(analysis_record.get("id", "")).strip()
        if not student_id or not analysis_id:
            return {"success": False, "error": "student_id and analysis_id are required."}

        nonce = secrets.token_hex(8)
        token = self._sign(student_id, analysis_id, nonce)
        now = time.time()

        summary = {
            "id": analysis_id,
            "target_role": analysis_record.get("target_role", "Unknown Role"),
            "company": analysis_record.get("company", "General"),
            "ats_score": analysis_record.get("ats_score"),
            "created_at": analysis_record.get("created_at", ""),
        }

        with self._lock:
            self._pending[token] = {
                "student_id": student_id,
                "analysis_id": analysis_id,
                "nonce": nonce,
                "created_at": now,
            }

        return {
            "success": True,
            "confirmation_required": True,
            "confirmation_token": token,
            "selected_record": summary,
            "prompt_message": (
                f"Are you sure you want to delete the analysis for "
                f"'{summary['target_role']}' at '{summary['company']}' "
                f"(Score: {summary['ats_score']})?"
            ),
        }

    def verify_and_consume_confirmation(
        self,
        student_id: str,
        analysis_id: str,
        confirmation_token: str,
    ) -> Dict[str, Any]:
        """
        Verifies that `confirmation_token` matches `(student_id, analysis_id)`,
        has not expired, and has not already been used.
        """
        if not confirmation_token:
            return {
                "confirmed": False,
                "error": "Confirmation token is required before deleting this analysis.",
            }

        now = time.time()
        with self._lock:
            entry = self._pending.get(confirmation_token)
            if not entry:
                return {
                    "confirmed": False,
                    "error": "Invalid or already-used confirmation token.",
                }
            if (now - entry["created_at"]) > self.ttl_seconds:
                del self._pending[confirmation_token]
                return {
                    "confirmed": False,
                    "error": "Confirmation expired. Please select the analysis and confirm again.",
                }
            if entry["student_id"] != student_id or entry["analysis_id"] != str(analysis_id):
                return {
                    "confirmed": False,
                    "error": (
                        "Selected analysis mismatch: confirmation token does not match "
                        "the requested record."
                    ),
                }
            del self._pending[confirmation_token]

        return {"confirmed": True, "analysis_id": str(analysis_id)}
