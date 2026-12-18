"""Separates required skills from preferred skills in job-description matching.

Classifies skills into `required`, `preferred`, or `uncertain` based on explicit
section headers and preference cues in the job description, so students are not
misled into thinking a missing optional preference disqualifies them.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List


REQUIRED_CUES = ("required", "must have", "essential", "minimum qualifications", "mandatory")
PREFERRED_CUES = ("preferred", "nice to have", "bonus", "plus", "optional", "good to have")


def classify_jd_skills_required_vs_preferred(
    job_description: str,
    skills: Iterable[str],
) -> Dict[str, Any]:
    """Classify JD skills into required, preferred, or uncertain buckets."""
    lines = [ln.strip() for ln in (job_description or "").splitlines() if ln.strip()]
    required: List[str] = []
    preferred: List[str] = []
    uncertain: List[str] = []

    for raw_skill in skills or []:
        skill = (raw_skill or "").strip()
        if not skill:
            continue
        pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(skill)}(?![A-Za-z0-9_])", re.IGNORECASE)
        bucket = "uncertain"
        current_section = "uncertain"

        for line in lines:
            lowered = line.lower()
            if any(cue in lowered for cue in PREFERRED_CUES):
                current_section = "preferred"
            elif any(cue in lowered for cue in REQUIRED_CUES):
                current_section = "required"

            if pattern.search(line):
                if any(cue in lowered for cue in PREFERRED_CUES):
                    bucket = "preferred"
                elif any(cue in lowered for cue in REQUIRED_CUES):
                    bucket = "required"
                else:
                    bucket = current_section
                break

        if bucket == "required":
            required.append(skill)
        elif bucket == "preferred":
            preferred.append(skill)
        else:
            uncertain.append(skill)

    return {
        "required_skills": required,
        "preferred_skills": preferred,
        "uncertain_skills": uncertain,
        "classification_note": (
            "Skills without explicit required/preferred language are labeled as uncertain."
            if uncertain
            else "All skills classified from explicit job-description requirements."
        ),
    }
