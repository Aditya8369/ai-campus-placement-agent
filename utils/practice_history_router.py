"""Activity-type labeling and routing for practice history entries.

Keeps group-discussion (GD), mock interview, and self-introduction history
clearly labeled and routed to their respective review screens.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List


ACTIVITY_METADATA: Dict[str, Dict[str, str]] = {
    "interview": {
        "label": "Mock Interview",
        "route_prefix": "/interview/review",
    },
    "group_discussion": {
        "label": "Group Discussion",
        "route_prefix": "/gd/review",
    },
    "self_introduction": {
        "label": "Self Introduction",
        "route_prefix": "/intro/review",
    },
}


@dataclass(frozen=True)
class PracticeHistoryItem:
    """Normalized practice history entry with explicit activity label and route."""

    session_id: str
    activity_type: str
    activity_label: str
    title: str
    review_url: str
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize history item for UI rendering."""
        return {
            "session_id": self.session_id,
            "activity_type": self.activity_type,
            "activity_label": self.activity_label,
            "title": self.title,
            "review_url": self.review_url,
            "created_at": self.created_at,
        }


def normalize_practice_history_entry(entry: Dict[str, Any]) -> PracticeHistoryItem:
    """Attach explicit activity label and detail route to a practice history record."""
    raw_type = str(entry.get("activity_type") or "interview").strip().lower()
    meta = ACTIVITY_METADATA.get(raw_type, ACTIVITY_METADATA["interview"])
    session_id = str(entry.get("session_id") or "")
    return PracticeHistoryItem(
        session_id=session_id,
        activity_type=raw_type if raw_type in ACTIVITY_METADATA else "interview",
        activity_label=meta["label"],
        title=str(entry.get("title") or meta["label"]),
        review_url=f"{meta['route_prefix']}/{session_id}",
        created_at=str(entry.get("created_at") or ""),
    )


def filter_history_by_activity(
    entries: Iterable[Dict[str, Any]],
    activity_type: Optional[str] = None,
) -> List[PracticeHistoryItem]:
    """Normalize and optionally filter practice history by activity_type."""
    normalized = [normalize_practice_history_entry(e) for e in (entries or [])]
    if not activity_type:
        return normalized
    target = activity_type.strip().lower()
    return [item for item in normalized if item.activity_type == target]
