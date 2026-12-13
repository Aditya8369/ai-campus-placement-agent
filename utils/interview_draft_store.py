"""
Interview Answer Draft Store (utils/interview_draft_store.py)
=============================================================
Persists in-progress mock interview answer drafts per (student_id, session_id,
question_id) so accidental page refreshes or network drops never lose typed
answers. Drafts expire automatically and are cleared upon final submission (#1605).
"""

import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional


class InterviewDraftStore:
    """Thread-safe draft store for mock interview answers."""

    def __init__(self, ttl_seconds: int = 86400) -> None:
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._drafts: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _key(student_id: str, session_id: str, question_id: str) -> str:
        return f"{student_id.strip()}::{session_id.strip()}::{question_id.strip()}"

    def save_draft(
        self,
        student_id: str,
        session_id: str,
        question_id: str,
        answer_text: str,
    ) -> Dict[str, Any]:
        if not student_id or not session_id or not question_id:
            return {"success": False, "error": "student_id, session_id, and question_id are required."}

        k = self._key(student_id, session_id, question_id)
        now = time.time()
        entry = {
            "student_id": student_id,
            "session_id": session_id,
            "question_id": question_id,
            "answer_text": answer_text or "",
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "_ts": now,
        }
        with self._lock:
            self._drafts[k] = entry

        return {
            "success": True,
            "saved_at": entry["saved_at"],
            "character_count": len(entry["answer_text"]),
        }

    def load_draft(self, student_id: str, session_id: str, question_id: str) -> Dict[str, Any]:
        k = self._key(student_id, session_id, question_id)
        now = time.time()
        with self._lock:
            entry = self._drafts.get(k)
            if not entry:
                return {"success": True, "has_draft": False, "answer_text": ""}
            if (now - entry["_ts"]) > self.ttl_seconds:
                del self._drafts[k]
                return {"success": True, "has_draft": False, "answer_text": "", "expired": True}
            return {
                "success": True,
                "has_draft": True,
                "answer_text": entry["answer_text"],
                "saved_at": entry["saved_at"],
            }

    def clear_draft(self, student_id: str, session_id: str, question_id: str) -> Dict[str, Any]:
        k = self._key(student_id, session_id, question_id)
        with self._lock:
            removed = self._drafts.pop(k, None) is not None
        return {"success": True, "removed": removed}
