"""
Canonical Score Normalizer for Dashboard & Report Exports (utils/score_consistency.py)
======================================================================================
Provides a single source of truth for extracting, rounding, and clamping
ATS, skill-match, and overall readiness scores so PDF, Markdown, CSV, and
JSON exports always match the numbers shown on the student dashboard (#1594).
"""

from typing import Any, Dict, Optional


def _clamp_score(value: Any, default: float = 0.0) -> int:
    """Normalizes a numeric score into an integer in [0, 100] using round-half-up."""
    if value is None or value == "":
        return int(round(default))
    try:
        num = float(value)
    except (TypeError, ValueError):
        return int(round(default))
    clamped = max(0.0, min(100.0, num))
    return int(clamped + 0.5)


def extract_canonical_scores(analysis_record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extracts canonical integer scores from an analysis record so both the
    dashboard and every export format render identical values.
    """
    rec = analysis_record or {}
    raw_ats = rec.get("ats_score")
    if raw_ats is None:
        raw_ats = rec.get("score")

    ats_score = _clamp_score(raw_ats, default=0.0)
    skill_match = _clamp_score(rec.get("skill_match_score", ats_score), default=ats_score)
    experience_score = _clamp_score(rec.get("experience_score", ats_score), default=ats_score)

    overall_raw = rec.get("overall_readiness_score")
    if overall_raw is not None:
        overall = _clamp_score(overall_raw)
    else:
        overall = _clamp_score((ats_score + skill_match + experience_score) / 3.0)

    return {
        "ats_score": ats_score,
        "skill_match_score": skill_match,
        "experience_score": experience_score,
        "overall_readiness_score": overall,
    }


def verify_export_matches_dashboard(
    dashboard_scores: Dict[str, Any],
    export_scores: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Compares dashboard scores against exported report scores and reports
    any discrepancies.
    """
    mismatches: Dict[str, Dict[str, Any]] = {}
    for key in ("ats_score", "skill_match_score", "experience_score", "overall_readiness_score"):
        d_val = dashboard_scores.get(key)
        e_val = export_scores.get(key)
        if d_val != e_val:
            mismatches[key] = {"dashboard": d_val, "export": e_val}

    return {
        "consistent": len(mismatches) == 0,
        "mismatches": mismatches,
    }
