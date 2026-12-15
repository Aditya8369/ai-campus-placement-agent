"""Disclosure helpers for readiness scores computed from incomplete resume text.

Identifies missing sections, unreadable pages, or partial text extraction
and generates plain-language explanations so students understand why a
readiness score may be lower or less reliable than expected.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence


CORE_RESUME_SECTIONS: Tuple[str, ...] = (
    "contact",
    "education",
    "skills",
    "projects",
    "experience",
)

SECTION_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "contact": ("email", "phone", "linkedin", "github", "@"),
    "education": ("education", "university", "college", "b.tech", "b.e", "cgpa", "gpa", "degree"),
    "skills": ("skills", "technologies", "languages", "frameworks", "tools"),
    "projects": ("projects", "built", "developed", "implemented", "github"),
    "experience": ("experience", "internship", "intern", "worked", "employment"),
}

MIN_EXPECTED_WORD_COUNT = 80


@dataclass(frozen=True)
class IncompleteScoreDisclosure:
    """Structured disclosure describing whether a readiness score used incomplete text."""

    is_incomplete: bool
    confidence_level: str
    headline: str
    missing_sections: List[str] = field(default_factory=list)
    unreadable_pages: List[int] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        """Serialize the disclosure to a JSON-friendly dictionary."""
        return {
            "is_incomplete": self.is_incomplete,
            "confidence_level": self.confidence_level,
            "headline": self.headline,
            "missing_sections": list(self.missing_sections),
            "unreadable_pages": list(self.unreadable_pages),
            "reasons": list(self.reasons),
            "recommendations": list(self.recommendations),
        }


def detect_missing_resume_sections(
    resume_text: str,
    required_sections: Sequence[str] = CORE_RESUME_SECTIONS,
) -> List[str]:
    """Return core resume sections that appear absent from extracted text."""
    lowered = (resume_text or "").lower()
    if not lowered.strip():
        return list(required_sections)

    missing: List[str] = []
    for section in required_sections:
        keywords = SECTION_KEYWORDS.get(section, (section,))
        if not any(kw in lowered for kw in keywords):
            missing.append(section)
    return missing


def _determine_confidence_level(
    word_count: int,
    missing_sections: Sequence[str],
    unreadable_pages: Sequence[int],
    extraction_truncated: bool,
) -> str:
    """Compute a plain-language confidence label ('high', 'medium', or 'low')."""
    if word_count == 0 or extraction_truncated or len(missing_sections) >= 3 or len(unreadable_pages) >= 2:
        return "low"
    if word_count < MIN_EXPECTED_WORD_COUNT or len(missing_sections) >= 1 or len(unreadable_pages) == 1:
        return "medium"
    return "high"


def build_incomplete_resume_disclosure(
    resume_text: str,
    unreadable_pages: Optional[Iterable[int]] = None,
    extraction_truncated: bool = False,
    min_word_count: int = MIN_EXPECTED_WORD_COUNT,
) -> IncompleteScoreDisclosure:
    """Build a disclosure explaining if a readiness score is based on incomplete text."""
    text = (resume_text or "").strip()
    words = text.split()
    word_count = len(words)
    bad_pages = sorted({int(p) for p in (unreadable_pages or []) if int(p) > 0})
    missing_sections = detect_missing_resume_sections(text)

    reasons: List[str] = []
    recommendations: List[str] = []

    if word_count == 0:
        reasons.append("No readable text could be extracted from the uploaded resume.")
        recommendations.append("Upload a text-based PDF or DOCX file instead of a scanned image.")
    elif word_count < min_word_count:
        reasons.append(
            f"Only {word_count} words were extracted, which is shorter than a typical resume."
        )
        recommendations.append("Check that all resume pages and columns were extracted.")

    if extraction_truncated:
        reasons.append("The extracted resume text was truncated before scoring completed.")
        recommendations.append("Shorten the resume or remove embedded large tables/images.")

    if bad_pages:
        page_list = ", ".join(str(p) for p in bad_pages)
        reasons.append(f"Pages {page_list} produced little or no readable text.")
        recommendations.append("Re-export those pages as selectable text without flattened images.")

    if missing_sections:
        joined = ", ".join(missing_sections)
        reasons.append(f"Could not detect standard resume sections: {joined}.")
        recommendations.append(
            "Ensure section headings like Education, Skills, Projects, and Experience are clearly labeled."
        )

    is_incomplete = bool(reasons)
    confidence = _determine_confidence_level(
        word_count=word_count,
        missing_sections=missing_sections,
        unreadable_pages=bad_pages,
        extraction_truncated=extraction_truncated,
    )

    if not is_incomplete:
        headline = "Readiness score is based on complete extracted resume text."
    elif confidence == "low":
        headline = "Readiness score may be unreliable because key resume content is missing or unreadable."
    else:
        headline = "Readiness score was calculated from partially extracted resume text."

    return IncompleteScoreDisclosure(
        is_incomplete=is_incomplete,
        confidence_level=confidence,
        headline=headline,
        missing_sections=missing_sections,
        unreadable_pages=bad_pages,
        reasons=reasons,
        recommendations=recommendations,
    )


def attach_disclosure_to_score_payload(
    score_payload: Dict[str, object],
    resume_text: str,
    unreadable_pages: Optional[Iterable[int]] = None,
    extraction_truncated: bool = False,
) -> Dict[str, object]:
    """Attach an 'incomplete_text_disclosure' block to an existing score response."""
    updated = dict(score_payload or {})
    disclosure = build_incomplete_resume_disclosure(
        resume_text=resume_text,
        unreadable_pages=unreadable_pages,
        extraction_truncated=extraction_truncated,
    )
    updated["incomplete_text_disclosure"] = disclosure.to_dict()
    return updated


def format_disclosure_banner_text(disclosure: IncompleteScoreDisclosure) -> str:
    """Format a concise multi-line banner message for UI or CLI display."""
    if not disclosure.is_incomplete:
        return disclosure.headline
    lines = [disclosure.headline]
    for reason in disclosure.reasons:
        lines.append(f"- {reason}")
    if disclosure.recommendations:
        lines.append(f"Next step: {disclosure.recommendations[0]}")
    return "\n".join(lines)


def estimate_text_completeness_ratio(
    resume_text: str,
    unreadable_pages: Optional[Iterable[int]] = None,
    total_pages: Optional[int] = None,
) -> float:
    """Estimate a 0.0-1.0 completeness ratio for extracted resume text."""
    text = (resume_text or "").strip()
    if not text:
        return 0.0

    missing = detect_missing_resume_sections(text)
    section_score = max(0.0, 1.0 - (len(missing) / max(1, len(CORE_RESUME_SECTIONS))))

    bad_pages = len({int(p) for p in (unreadable_pages or []) if int(p) > 0})
    if total_pages and total_pages > 0:
        page_score = max(0.0, 1.0 - (bad_pages / total_pages))
    else:
        page_score = 1.0 if bad_pages == 0 else max(0.2, 1.0 - 0.25 * bad_pages)

    word_factor = min(1.0, len(text.split()) / float(MIN_EXPECTED_WORD_COUNT))
    return round((0.45 * section_score) + (0.35 * page_score) + (0.20 * word_factor), 2)


def summarize_missing_content_for_ui(disclosure: IncompleteScoreDisclosure) -> Dict[str, object]:
    """Return a compact UI-ready summary of missing sections and unreadable pages."""
    return {
        "show_warning": disclosure.is_incomplete,
        "confidence": disclosure.confidence_level,
        "missing_sections_count": len(disclosure.missing_sections),
        "unreadable_pages_count": len(disclosure.unreadable_pages),
        "primary_message": disclosure.reasons[0] if disclosure.reasons else disclosure.headline,
    }
