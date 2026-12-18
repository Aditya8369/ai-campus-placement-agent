"""Pause and resume state management for mock interview sessions."""

from __future__ import annotations

from typing import Any, Dict, List


class PausableInterviewSession:
    """Tracks interview question index, saved answers, and paused status."""

    def __init__(self, session_id: str, total_questions: int) -> None:
        self.session_id = session_id
        self.total_questions = max(1, int(total_questions))
        self.current_index = 0
        self.is_paused = False
        self.answers: Dict[int, str] = {}

    def pause(self, current_answer: str = "") -> Dict[str, Any]:
        """Pause the interview and save any in-progress answer."""
        if current_answer:
            self.answers[self.current_index] = current_answer
        self.is_paused = True
        return self.to_dict()

    def resume(self) -> Dict[str, Any]:
        """Resume the interview from the saved question index."""
        self.is_paused = False
        return self.to_dict()

    def to_dict(self) -> Dict[str, Any]:
        """Serialize session state."""
        return {
            "session_id": self.session_id,
            "current_index": self.current_index,
            "total_questions": self.total_questions,
            "is_paused": self.is_paused,
            "saved_answers_count": len(self.answers),
        }
