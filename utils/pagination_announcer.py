"""Accessible pagination state and live-region announcement helpers.

Generates ARIA attributes, result range summaries, and polite screen-reader
announcements for paginated lists without unexpectedly moving focus.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class PaginationAccessibilityState:
    """Accessible metadata and live-region announcement for a paginated list."""

    current_page: int
    total_pages: int
    page_size: int
    total_items: int
    start_item: int
    end_item: int
    has_previous: bool
    has_next: bool
    announcement_text: str
    aria_live: str = "polite"

    def to_dict(self) -> Dict[str, Any]:
        """Serialize pagination accessibility state for templates or JSON APIs."""
        return {
            "current_page": self.current_page,
            "total_pages": self.total_pages,
            "page_size": self.page_size,
            "total_items": self.total_items,
            "start_item": self.start_item,
            "end_item": self.end_item,
            "has_previous": self.has_previous,
            "has_next": self.has_next,
            "announcement_text": self.announcement_text,
            "aria_live": self.aria_live,
        }


def build_pagination_a11y_state(
    current_page: int,
    page_size: int,
    total_items: int,
    item_label: str = "results",
) -> PaginationAccessibilityState:
    """Compute accessible pagination metadata and a concise live-region announcement."""
    safe_size = max(1, int(page_size))
    safe_total = max(0, int(total_items))
    total_pages = max(1, (safe_total + safe_size - 1) // safe_size) if safe_total > 0 else 1
    safe_page = min(max(1, int(current_page)), total_pages)

    if safe_total == 0:
        return PaginationAccessibilityState(
            current_page=1,
            total_pages=1,
            page_size=safe_size,
            total_items=0,
            start_item=0,
            end_item=0,
            has_previous=False,
            has_next=False,
            announcement_text=f"Showing 0 {item_label}.",
        )

    start_item = (safe_page - 1) * safe_size + 1
    end_item = min(safe_page * safe_size, safe_total)
    announcement = (
        f"Page {safe_page} of {total_pages}: showing {start_item} to {end_item} "
        f"of {safe_total} {item_label}."
    )

    return PaginationAccessibilityState(
        current_page=safe_page,
        total_pages=total_pages,
        page_size=safe_size,
        total_items=safe_total,
        start_item=start_item,
        end_item=end_item,
        has_previous=safe_page > 1,
        has_next=safe_page < total_pages,
        announcement_text=announcement,
    )
