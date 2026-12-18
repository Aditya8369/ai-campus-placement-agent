"""Plain-language ATS score breakdown and explanation generator."""

from __future__ import annotations

from typing import Any, Dict, List


def explain_ats_score(
    score: int,
    matched_keywords: List[str],
    missing_keywords: List[str],
    has_quantified_impact: bool = True,
) -> Dict[str, Any]:
    """Return a plain-language explanation for an ATS score."""
    safe_score = max(0, min(100, int(score)))
    if safe_score >= 80:
        band = "Strong Match"
    elif safe_score >= 60:
        band = "Moderate Match"
    else:
        band = "Needs Improvement"

    factors = [
        f"Matched {len(matched_keywords)} key skills from the target role.",
        f"Missing {len(missing_keywords)} recommended skills.",
        "Includes measurable outcomes." if has_quantified_impact else "Add metrics/numbers to project bullets.",
    ]
    return {
        "score": safe_score,
        "band": band,
        "factors": factors,
    }
