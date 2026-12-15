"""Detection and user-friendly guidance for image-only (scanned) PDF resumes.

Identifies PDFs whose pages contain no selectable text so the application can
warn the student clearly instead of silently running an incomplete analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence


MIN_READABLE_CHARS_PER_PAGE = 20


@dataclass(frozen=True)
class ImageOnlyPDFReport:
    """Result of inspecting extracted per-page text from a PDF resume."""

    is_image_only: bool
    is_partially_scanned: bool
    total_pages: int
    readable_pages: List[int] = field(default_factory=list)
    empty_pages: List[int] = field(default_factory=list)
    warning_title: str = ""
    warning_message: str = ""
    instructions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize report to a JSON-friendly dictionary."""
        return {
            "is_image_only": self.is_image_only,
            "is_partially_scanned": self.is_partially_scanned,
            "total_pages": self.total_pages,
            "readable_pages": list(self.readable_pages),
            "empty_pages": list(self.empty_pages),
            "warning_title": self.warning_title,
            "warning_message": self.warning_message,
            "instructions": list(self.instructions),
        }


def inspect_pdf_pages_for_text(
    page_texts: Sequence[str],
    min_chars_per_page: int = MIN_READABLE_CHARS_PER_PAGE,
) -> ImageOnlyPDFReport:
    """Inspect per-page extracted text to detect image-only or scanned PDFs."""
    pages = list(page_texts or [])
    total_pages = len(pages)

    if total_pages == 0:
        return ImageOnlyPDFReport(
            is_image_only=True,
            is_partially_scanned=False,
            total_pages=0,
            readable_pages=[],
            empty_pages=[],
            warning_title="No Readable Pages Found",
            warning_message="The uploaded PDF appears empty or contains no extractable text.",
            instructions=[
                "Export your resume directly as a text-based PDF from Word, Google Docs, or LaTeX.",
                "Alternatively, upload a .docx file or paste your resume text.",
            ],
        )

    readable: List[int] = []
    empty: List[int] = []
    for idx, text in enumerate(pages, start=1):
        cleaned = " ".join((text or "").split())
        if len(cleaned) >= min_chars_per_page:
            readable.append(idx)
        else:
            empty.append(idx)

    if not readable:
        return ImageOnlyPDFReport(
            is_image_only=True,
            is_partially_scanned=False,
            total_pages=total_pages,
            readable_pages=[],
            empty_pages=empty,
            warning_title="Scanned or Image-Only PDF Detected",
            warning_message=(
                f"None of the {total_pages} page(s) in this PDF contain selectable text. "
                "Text extraction is unavailable for scanned images."
            ),
            instructions=[
                "Re-export your resume as a selectable-text PDF instead of scanning or screenshotting it.",
                "Or upload a .docx version of your resume for accurate analysis.",
            ],
        )

    if empty:
        page_list = ", ".join(str(p) for p in empty)
        return ImageOnlyPDFReport(
            is_image_only=False,
            is_partially_scanned=True,
            total_pages=total_pages,
            readable_pages=readable,
            empty_pages=empty,
            warning_title="Some PDF Pages Have No Selectable Text",
            warning_message=(
                f"Page(s) {page_list} of {total_pages} appear to be image-only or blank."
            ),
            instructions=[
                "Verify that important sections are not embedded as images on those pages.",
            ],
        )

    return ImageOnlyPDFReport(
        is_image_only=False,
        is_partially_scanned=False,
        total_pages=total_pages,
        readable_pages=readable,
        empty_pages=[],
        warning_title="",
        warning_message="",
        instructions=[],
    )
