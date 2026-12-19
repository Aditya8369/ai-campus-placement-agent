"""In-memory store for saving clipped job descriptions for later review."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List
import uuid


@dataclass
class ClippedJob:
    job_id: str
    title: str
    text: str
    source_url: str = ""
    saved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ClippedJobsStore:
    """Simple store to save, list, and remove clipped job descriptions."""

    def __init__(self) -> None:
        self._items: Dict[str, ClippedJob] = {}

    def save(self, title: str, text: str, source_url: str = "") -> ClippedJob:
        clean_title = (title or "").strip() or "Untitled Job"
        clean_text = (text or "").strip()
        if not clean_text:
            raise ValueError("Job description text cannot be empty.")
        item = ClippedJob(job_id=uuid.uuid4().hex[:12], title=clean_title, text=clean_text, source_url=source_url.strip())
        self._items[item.job_id] = item
        return item

    def list_all(self) -> List[ClippedJob]:
        return list(self._items.values())

    def delete(self, job_id: str) -> bool:
        return self._items.pop(job_id, None) is not None
