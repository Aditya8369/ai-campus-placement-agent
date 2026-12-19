"""
Accessible ReportLab PDF Metadata, Language & Section Outline Utilities (#1243)
=============================================================================
Provides a shared `AccessibleDocTemplate` subclass of `SimpleDocTemplate` that:
- Sets document `/Title`, `/Author`, `/Subject`, and PDF Catalog `/Lang`
- Strips student personal details (emails, phone numbers) from metadata fields
- Registers hierarchical PDF outline bookmarks (`/Outlines`) from section headings
"""

from __future__ import annotations

from functools import lru_cache
import re
from typing import Any, Dict, Optional

from utils.lazy_loader import lazy_import

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{6,}\d)")

DEFAULT_OUTLINE_LEVELS: Dict[str, int] = {
    "FallbackTitle": 0,
    "SectionH1": 0,
    "SectionH2": 1,
    "CertTitle": 0,
    "CertTarget": 1,
    "SkillsGapTitle": 0,
    "SkillsGapH2": 1,
    "TranscriptTitle": 0,
    "TranscriptH1": 0,
    "TranscriptH2": 1,
    "PrepSummaryTitle": 0,
    "PrepSummarySection": 0,
    "CheatSheetTitle": 0,
    "CheatSheetSecHdr": 0,
    "ATS_Heading": 0,
    "ResumeTitle": 0,
    "ResumeSectionHeader": 0,
}

_LOCALE_TO_BCP47: Dict[str, str] = {
    "en": "en-US",
    "en-us": "en-US",
    "en-gb": "en-GB",
    "hi": "hi-IN",
    "hi-in": "hi-IN",
    "te": "te-IN",
    "te-in": "te-IN",
    "es": "es-ES",
    "es-es": "es-ES",
}


def normalize_pdf_lang(language: Optional[str]) -> str:
    """Normalize a locale or language code into a valid PDF Catalog `/Lang` tag."""
    raw = str(language or "").strip()
    if not raw:
        return "en-US"
    lowered = raw.replace("_", "-").lower()
    if lowered in _LOCALE_TO_BCP47:
        return _LOCALE_TO_BCP47[lowered]
    if re.match(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*$", raw.replace("_", "-")):
        return raw.replace("_", "-")
    return "en-US"


def sanitize_pdf_metadata_value(
    value: Any,
    *,
    default: str = "AI Campus Placement Report",
    max_length: int = 160,
) -> str:
    """
    Sanitize PDF Info metadata values so candidate emails, phone numbers,
    or multi-line resume snippets never appear in `/Title`, `/Author`, or `/Subject`.
    """
    if value is None:
        return default
    cleaned = str(value)
    cleaned = _EMAIL_RE.sub("", cleaned)
    cleaned = _PHONE_RE.sub("", cleaned)
    cleaned = " ".join(cleaned.split())
    cleaned = re.sub(r"\s*[-|,:]+\s*$", "", cleaned).strip()
    if not cleaned:
        return default
    if len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3].rstrip() + "..."
    return cleaned


@lru_cache(maxsize=1)
def get_accessible_doc_template_class():
    """Build and cache AccessibleDocTemplate on first use so reportlab stays lazy."""
    SimpleDocTemplate = lazy_import("reportlab.platypus", "SimpleDocTemplate")

    class _AccessibleDocTemplate(SimpleDocTemplate):
        """
        Accessible ReportLab document builder that configures `/Title`, `/Author`,
        `/Subject`, Catalog `/Lang`, and automatic section outline bookmarks (`/Outlines`).
        """

        def __init__(
            self,
            filename: Any,
            *,
            title: str = "AI Campus Placement Report",
            author: str = "AI Campus Placement Agent",
            subject: str = "Placement Preparation Report",
            lang: str = "en-US",
            outline_style_names: Optional[Dict[str, int]] = None,
            open_outlines: bool = True,
            **kwargs: Any,
        ) -> None:
            self._outline_style_names = dict(outline_style_names or DEFAULT_OUTLINE_LEVELS)
            self._bookmark_counter = 0
            self._max_next_level = 0
            self._open_outlines = open_outlines

            super().__init__(
                filename,
                title=sanitize_pdf_metadata_value(title, default="AI Campus Placement Report"),
                author=sanitize_pdf_metadata_value(author, default="AI Campus Placement Agent"),
                subject=sanitize_pdf_metadata_value(subject, default="Placement Preparation Report"),
                lang=normalize_pdf_lang(lang),
                **kwargs,
            )

        def handle_documentBegin(self) -> None:
            """Set viewer preferences so PDF viewers show the document title instead of filename."""
            super().handle_documentBegin()
            canv = getattr(self, "canv", None)
            if canv is not None and hasattr(canv, "setViewerPreference"):
                try:
                    canv.setViewerPreference("DisplayDocTitle", "true")
                except Exception:
                    pass

        def afterFlowable(self, flowable: Any) -> None:
            style = getattr(flowable, "style", None)
            style_name = getattr(style, "name", None)
            if style_name not in self._outline_style_names:
                return
            if not hasattr(flowable, "getPlainText"):
                return

            raw_heading = flowable.getPlainText()
            heading_text = " ".join(str(raw_heading or "").split()).strip()
            if not heading_text:
                return

            requested_level = int(self._outline_style_names[style_name])
            level = max(0, min(requested_level, self._max_next_level))
            self._max_next_level = level + 1

            key = f"section_outline_{self._bookmark_counter}"
            self._bookmark_counter += 1
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(heading_text[:120], key, level=level, closed=False)
            if self._open_outlines and self._bookmark_counter == 1:
                self.canv.showOutline()

    _AccessibleDocTemplate.__name__ = "AccessibleDocTemplate"
    return _AccessibleDocTemplate


def __getattr__(name: str) -> Any:
    if name == "AccessibleDocTemplate":
        return get_accessible_doc_template_class()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
