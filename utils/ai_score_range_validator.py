"""Range validation and safe normalization for AI-generated placement scores.

Ensures malformed, negative, missing, or out-of-range AI scores do not distort
dashboards and reports, and returns a recoverable error when unusable.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_SCORE_RANGES: Dict[str, Tuple[float, float]] = {
    "ats_score": (0.0, 100.0),
    "readiness_score": (0.0, 100.0),
    "skill_match_score": (0.0, 100.0),
    "communication_score": (0.0, 10.0),
    "confidence_rating": (1.0, 5.0),
}


@dataclass(frozen=True)
class ScoreValidationResult:
    """Result of validating or normalizing AI-generated score fields."""

    is_valid: bool
    normalized_scores: Dict[str, Optional[float]] = field(default_factory=dict)
    out_of_range_fields: List[str] = field(default_factory=list)
    missing_fields: List[str] = field(default_factory=list)
    error_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize validation result to a JSON-friendly dictionary."""
        return {
            "is_valid": self.is_valid,
            "normalized_scores": dict(self.normalized_scores),
            "out_of_range_fields": list(self.out_of_range_fields),
            "missing_fields": list(self.missing_fields),
            "error_message": self.error_message,
        }


def validate_ai_scores(
    scores: Optional[Dict[str, Any]],
    ranges: Optional[Dict[str, Tuple[float, float]]] = None,
    clamp_out_of_range: bool = False,
) -> ScoreValidationResult:
    """Validate AI score values against their documented [min, max] ranges."""
    active_ranges = ranges or DEFAULT_SCORE_RANGES
    payload = scores if isinstance(scores, dict) else {}

    normalized: Dict[str, Optional[float]] = {}
    out_of_range: List[str] = []
    missing: List[str] = []

    for field_name, (low, high) in active_ranges.items():
        if field_name not in payload or payload[field_name] is None:
            missing.append(field_name)
            normalized[field_name] = None
            continue

        raw = payload[field_name]
        if isinstance(raw, bool) or not isinstance(raw, (int, float)) or math.isnan(raw) or math.isinf(raw):
            out_of_range.append(field_name)
            normalized[field_name] = None
            continue

        val = float(raw)
        if val < low or val > high:
            out_of_range.append(field_name)
            normalized[field_name] = max(low, min(high, val)) if clamp_out_of_range else None
        else:
            normalized[field_name] = round(val, 2)

    is_valid = not out_of_range or clamp_out_of_range
    if out_of_range and not clamp_out_of_range:
        error_msg = (
            f"AI returned out-of-range or invalid score(s) for: {', '.join(out_of_range)}. "
            "Please retry the analysis."
        )
    else:
        error_msg = ""

    return ScoreValidationResult(
        is_valid=is_valid,
        normalized_scores=normalized,
        out_of_range_fields=out_of_range,
        missing_fields=missing,
        error_message=error_msg,
    )
