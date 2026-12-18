"""Private per-analysis note storage and export/deletion helpers.

Allows signed-in students to attach an optional, editable personal note to a
saved analysis, while keeping notes private to the owning user and supporting
inclusion in personal data exports or deletion.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple


class PrivateAnalysisNoteStore:
    """In-memory user-scoped store for private notes on saved analyses."""

    def __init__(self) -> None:
        self._notes: Dict[Tuple[str, str], str] = {}

    def set_note(self, user_id: str, analysis_id: str, note_text: str) -> str:
        """Save or update a private note for (user_id, analysis_id)."""
        cleaned = (note_text or "").strip()[:2000]
        self._notes[(str(user_id), str(analysis_id))] = cleaned
        return cleaned

    def get_note(self, user_id: str, analysis_id: str) -> Optional[str]:
        """Retrieve the private note for (user_id, analysis_id), or None."""
        return self._notes.get((str(user_id), str(analysis_id)))

    def delete_note(self, user_id: str, analysis_id: str) -> bool:
        """Delete the private note when an analysis or note is deleted."""
        return self._notes.pop((str(user_id), str(analysis_id)), None) is not None

    def export_user_notes(self, user_id: str) -> Dict[str, str]:
        """Return all private notes belonging to `user_id` for personal export."""
        uid = str(user_id)
        return {aid: text for (owner, aid), text in self._notes.items() if owner == uid}
