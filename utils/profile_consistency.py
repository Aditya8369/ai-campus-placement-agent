"""Compare resume details with pasted professional profile text."""

from __future__ import annotations

import re
from typing import Dict, Set

_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


def compare_years(resume_text: str, profile_text: str) -> Dict[str, list]:
    """Compare 4-digit years mentioned in resume text vs pasted profile text."""
    r_years: Set[str] = set(_YEAR_RE.findall(resume_text or ""))
    p_years: Set[str] = set(_YEAR_RE.findall(profile_text or ""))
    return {
        "only_in_resume": sorted(r_years - p_years),
        "only_in_profile": sorted(p_years - r_years),
        "matched": sorted(r_years & p_years),
    }
