"""Source-excerpt attribution for job-description skill matching.

Links matched or missing skills back to the specific job-description lines or
excerpts that informed the comparison, safely truncating very long descriptions
and clarifying that the result is an automated comparison rather than an
official employer judgment.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List


MAX_EXCERPT_LENGTH = 160
COMPARISON_DISCLAIMER = (
    "Automated text comparison based on the pasted job description; "
    "not an official employer hiring decision."
)


@dataclass(frozen=True)
class SkillJDSourceLink:
    """Links a skill term to the job-description excerpt where it appeared."""

    skill: str
    excerpts: List[str] = field(default_factory=list)
    occurrence_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Serialize source link."""
        return {
            "skill": self.skill,
            "excerpts": list(self.excerpts),
            "occurrence_count": self.occurrence_count,
        }


def _truncate_excerpt(line: str, max_len: int = MAX_EXCERPT_LENGTH) -> str:
    collapsed = " ".join((line or "").split())
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 3].rstrip() + "..."


def extract_jd_excerpts_for_skills(
    job_description: str,
    skills: Iterable[str],
    max_excerpts_per_skill: int = 2,
) -> Dict[str, Any]:
    """Find job-description excerpts that mention each skill."""
    lines = [ln.strip() for ln in (job_description or "").splitlines() if ln.strip()]
    results: List[SkillJDSourceLink] = []

    for raw_skill in skills or []:
        skill = (raw_skill or "").strip()
        if not skill:
            continue
        pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(skill)}(?![A-Za-z0-9_])", re.IGNORECASE)
        matched_excerpts: List[str] = []
        count = 0
        for line in lines:
            if pattern.search(line):
                count += 1
                if len(matched_excerpts) < max_excerpts_per_skill:
                    matched_excerpts.append(_truncate_excerpt(line))
        results.append(
            SkillJDSourceLink(
                skill=skill,
                excerpts=matched_excerpts,
                occurrence_count=count,
            )
        )

    return {
        "disclaimer": COMPARISON_DISCLAIMER,
        "skill_sources": [r.to_dict() for r in results],
    }
