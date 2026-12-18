"""Page-level feedback submission helpers for important student pages."""

from __future__ import annotations

from typing import Any, Dict


def build_page_feedback_payload(
    page_path: str,
    rating: int,
    comment: str = "",
) -> Dict[str, Any]:
    """Validate and build a feedback payload for an important page."""
    safe_rating = max(1, min(5, int(rating)))
    return {
        "page_path": (page_path or "/").strip(),
        "rating": safe_rating,
        "comment": (comment or "").strip()[:1000],
    }
