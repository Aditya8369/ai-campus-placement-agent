"""User-scoped saved internships store with deadline and expiration tracking."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional


class SavedInternshipsStore:
    """Private per-user store for saving, listing, and removing internships."""

    def __init__(self) -> None:
        self._saved: Dict[str, Dict[str, Dict[str, Any]]] = {}

    def save_internship(self, user_id: str, internship: Dict[str, Any]) -> Dict[str, Any]:
        """Save an internship for `user_id`."""
        iid = str(internship.get("id") or "").strip()
        if not iid:
            raise ValueError("Internship id is required.")
        user_bucket = self._saved.setdefault(str(user_id), {})
        record = dict(internship)
        user_bucket[iid] = record
        return record

    def remove_internship(self, user_id: str, internship_id: str) -> bool:
        """Remove a saved internship for `user_id`."""
        user_bucket = self._saved.get(str(user_id), {})
        return user_bucket.pop(str(internship_id), None) is not None

    def list_saved(
        self,
        user_id: str,
        today: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        """Return saved internships for `user_id`, marking expired deadlines."""
        ref_date = today or date.today()
        user_bucket = self._saved.get(str(user_id), {})
        results: List[Dict[str, Any]] = []
        for item in user_bucket.values():
            entry = dict(item)
            raw_deadline = str(entry.get("deadline") or "").strip()
            is_expired = False
            if raw_deadline:
                try:
                    is_expired = date.fromisoformat(raw_deadline) < ref_date
                except ValueError:
                    is_expired = False
            entry["is_expired"] = is_expired
            results.append(entry)
        return results
