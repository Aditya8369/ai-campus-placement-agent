"""Optional report section filtering for exports.

Allows students to include or exclude optional report sections (e.g.,
project_deep_dive, interview_tips, salary_notes) while always preserving
essential context and score explanations.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, Tuple


ESSENTIAL_REPORT_SECTIONS: Tuple[str, ...] = (
    "ats_score",
    "score_explanation",
    "summary",
    "target_role",
)

OPTIONAL_REPORT_SECTIONS: Tuple[str, ...] = (
    "strengths",
    "missing_skills",
    "recommendations",
    "project_deep_dive",
    "interview_tips",
)


def filter_report_sections(
    report_data: Dict[str, Any],
    selected_optional_sections: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """Return a filtered report dict keeping essential sections + chosen optional ones."""
    data = dict(report_data or {})
    if selected_optional_sections is None:
        chosen = set(OPTIONAL_REPORT_SECTIONS)
    else:
        chosen = {s.strip() for s in selected_optional_sections if s and s.strip()}

    filtered: Dict[str, Any] = {}
    for key in ESSENTIAL_REPORT_SECTIONS:
        if key in data:
            filtered[key] = data[key]

    for key in OPTIONAL_REPORT_SECTIONS:
        if key in chosen and key in data:
            filtered[key] = data[key]

    filtered["included_optional_sections"] = [k for k in OPTIONAL_REPORT_SECTIONS if k in filtered]
    return filtered
