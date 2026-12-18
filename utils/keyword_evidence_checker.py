"""Distinguishes keyword mentions in a skills list from resume evidence.

Identifies whether a skill is demonstrated in project/experience sections
or only listed in a skills section, and explains why demonstrating skills
with concrete evidence strengthens ATS and recruiter evaluations.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List


def classify_skill_evidence(
    skill: str,
    skills_section_text: str,
    experience_and_projects_text: str,
) -> Dict[str, Any]:
    """Classify a skill as 'demonstrated', 'mentioned_only', or 'missing'."""
    cleaned = (skill or "").strip()
    pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(cleaned)}(?![A-Za-z0-9_])", re.IGNORECASE)

    in_evidence = bool(pattern.search(experience_and_projects_text or ""))
    in_skills = bool(pattern.search(skills_section_text or ""))

    if in_evidence:
        status = "demonstrated"
        explanation = f"'{cleaned}' is supported by concrete project or experience evidence."
    elif in_skills:
        status = "mentioned_only"
        explanation = (
            f"'{cleaned}' appears in your skills list, but no project or experience "
            "bullet demonstrates how you used it. Adding an example strengthens your match."
        )
    else:
        status = "missing"
        explanation = f"'{cleaned}' was not found in your skills list or project/experience sections."

    return {
        "skill": cleaned,
        "status": status,
        "explanation": explanation,
    }
