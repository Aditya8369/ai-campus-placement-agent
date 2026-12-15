"""Per-page resume extraction reporting to surface skipped or unreadable pages.

Identifies which pages of a multi-page resume failed parsing or yielded no
text so the user can decide whether to continue with partial text.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence


@dataclass(frozen=True)
class PageExtractionStatus:
    """Extraction outcome for a single resume page."""

    page_number: int
    parsed: bool
    char_count: int
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize page status to a dictionary."""
        return {
            "page_number": self.page_number,
            "parsed": self.parsed,
            "char_count": self.char_count,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class ResumePageExtractionReport:
    """Summary of per-page extraction results for a multi-page resume."""

    total_pages: int
    parsed_pages: List[int] = field(default_factory=list)
    unparsed_pages: List[int] = field(default_factory=list)
    page_statuses: List[PageExtractionStatus] = field(default_factory=list)
    can_continue_with_partial: bool = False
    warning_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize extraction report to a JSON-friendly dictionary."""
        return {
            "total_pages": self.total_pages,
            "parsed_pages": list(self.parsed_pages),
            "unparsed_pages": list(self.unparsed_pages),
            "page_statuses": [s.to_dict() for s in self.page_statuses],
            "can_continue_with_partial": self.can_continue_with_partial,
            "warning_message": self.warning_message,
        }


def build_page_extraction_report(
    page_texts: Sequence[Optional[str]],
    page_errors: Optional[Dict[int, str]] = None,
) -> ResumePageExtractionReport:
    """Build a per-page extraction report from extracted texts and optional errors."""
    pages = list(page_texts or [])
    errors = page_errors or {}
    parsed_pages: List[int] = []
    unparsed_pages: List[int] = []
    statuses: List[PageExtractionStatus] = []

    for idx, raw_text in enumerate(pages, start=1):
        if idx in errors:
            unparsed_pages.append(idx)
            statuses.append(
                PageExtractionStatus(
                    page_number=idx,
                    parsed=False,
                    char_count=0,
                    reason=str(errors[idx]),
                )
            )
            continue

        cleaned = (raw_text or "").strip()
        if not cleaned:
            unparsed_pages.append(idx)
            statuses.append(
                PageExtractionStatus(
                    page_number=idx,
                    parsed=False,
                    char_count=0,
                    reason="No selectable text extracted from this page.",
                )
            )
        else:
            parsed_pages.append(idx)
            statuses.append(
                PageExtractionStatus(
                    page_number=idx,
                    parsed=True,
                    char_count=len(cleaned),
                    reason="",
                )
            )

    total = len(pages)
    can_continue = bool(parsed_pages)
    if not pages:
        warning = "No pages were found in the uploaded document."
    elif unparsed_pages and parsed_pages:
        bad_list = ", ".join(str(p) for p in unparsed_pages)
        warning = (
            f"Page(s) {bad_list} of {total} could not be parsed. "
            "You can continue with the extracted text from the remaining pages or upload a clearer file."
        )
    elif unparsed_pages and not parsed_pages:
        warning = "None of the resume pages could be parsed."
    else:
        warning = ""

    return ResumePageExtractionReport(
        total_pages=total,
        parsed_pages=parsed_pages,
        unparsed_pages=unparsed_pages,
        page_statuses=statuses,
        can_continue_with_partial=can_continue,
        warning_message=warning,
    )
