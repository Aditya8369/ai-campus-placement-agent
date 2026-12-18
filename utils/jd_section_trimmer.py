"""Job-description boilerplate detection and editable review helpers.

Identifies common non-technical sections (benefits, equal-opportunity legal
disclaimers, company perks) so students can remove irrelevant text before
matching while preserving the original pasted text unless they choose to replace it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


BOILERPLATE_HEADINGS = (
    "benefits",
    "perks",
    "equal opportunity",
    "eeo",
    "about us",
    "legal",
    "compensation and benefits",
)


@dataclass(frozen=True)
class JDSectionPreview:
    """Represents a paragraph/section of a job description for user review."""

    index: int
    text: str
    is_likely_boilerplate: bool


def split_jd_for_review(job_description: str) -> List[JDSectionPreview]:
    """Split a job description into reviewable blocks, flagging likely boilerplate."""
    blocks = [b.strip() for b in (job_description or "").split("\n\n") if b.strip()]
    previews: List[JDSectionPreview] = []
    for idx, block in enumerate(blocks):
        lowered = block.lower()
        is_bp = any(h in lowered for h in BOILERPLATE_HEADINGS)
        previews.append(JDSectionPreview(index=idx, text=block, is_likely_boilerplate=is_bp))
    return previews


def build_cleaned_jd_from_selection(
    sections: List[JDSectionPreview],
    excluded_indices: List[int],
) -> str:
    """Reassemble job description excluding only user-selected section indices."""
    excluded = set(excluded_indices or [])
    kept = [sec.text for sec in sections if sec.index not in excluded]
    return "\n\n".join(kept)
