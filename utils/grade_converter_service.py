"""
CGPA, Percentage, and 4.0 GPA Converter Service (#1148)
=======================================================
Provides validated conversions across:
- `cgpa_10`: 10-point CGPA (0.0 to 10.0)
- `percentage`: Percentage marks (0.0 to 100.0)
- `gpa_4`: 4.0 GPA scale (0.0 to 4.0)

Uses a configurable university-specific CGPA-to-percentage multiplier
(default 9.5, as used by CBSE/AICTE and many Indian universities; institutions
such as Mumbai University or VTU may specify different multipliers).
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional

DEFAULT_CGPA_MULTIPLIER = 9.5
MIN_MULTIPLIER = 1.0
MAX_MULTIPLIER = 20.0

SUPPORTED_SCALES: Dict[str, Dict[str, Any]] = {
    "cgpa_10": {
        "key": "cgpa_10",
        "label": "10-point CGPA",
        "min": 0.0,
        "max": 10.0,
        "unit": "/ 10",
    },
    "percentage": {
        "key": "percentage",
        "label": "Percentage (%)",
        "min": 0.0,
        "max": 100.0,
        "unit": "%",
    },
    "gpa_4": {
        "key": "gpa_4",
        "label": "4.0 GPA",
        "min": 0.0,
        "max": 4.0,
        "unit": "/ 4.0",
    },
}

_SCALE_ALIASES = {
    "cgpa": "cgpa_10",
    "cgpa_10": "cgpa_10",
    "10": "cgpa_10",
    "10-point": "cgpa_10",
    "percentage": "percentage",
    "pct": "percentage",
    "percent": "percentage",
    "%": "percentage",
    "100": "percentage",
    "gpa": "gpa_4",
    "gpa_4": "gpa_4",
    "4": "gpa_4",
    "4.0": "gpa_4",
    "4-point": "gpa_4",
}


class GradeConversionError(ValueError):
    """Raised when scale, score value, or multiplier fails validation."""


def normalize_scale_key(raw_scale: Optional[str]) -> str:
    cleaned = str(raw_scale or "cgpa_10").strip().lower()
    canonical = _SCALE_ALIASES.get(cleaned)
    if not canonical:
        raise GradeConversionError(
            f"Unsupported grade scale '{raw_scale}'. Supported scales: 10-point CGPA (cgpa_10), Percentage (percentage), and 4.0 GPA (gpa_4)."
        )
    return canonical


def validate_multiplier(raw_multiplier: Any) -> float:
    if raw_multiplier is None or (isinstance(raw_multiplier, str) and not raw_multiplier.strip()):
        return DEFAULT_CGPA_MULTIPLIER
    try:
        mult = float(raw_multiplier)
    except (TypeError, ValueError) as exc:
        raise GradeConversionError("Multiplier must be a valid number.") from exc

    if not math.isfinite(mult) or mult < MIN_MULTIPLIER or mult > MAX_MULTIPLIER:
        raise GradeConversionError(
            f"CGPA-to-percentage multiplier must be between {MIN_MULTIPLIER} and {MAX_MULTIPLIER} (default {DEFAULT_CGPA_MULTIPLIER})."
        )
    return round(mult, 4)


def validate_grade_value(raw_value: Any, scale: str) -> float:
    canonical_scale = normalize_scale_key(scale)
    meta = SUPPORTED_SCALES[canonical_scale]
    if raw_value is None or (isinstance(raw_value, str) and not raw_value.strip()):
        raise GradeConversionError(f"Please enter a value for {meta['label']}.")

    try:
        val = float(raw_value)
    except (TypeError, ValueError) as exc:
        raise GradeConversionError(f"{meta['label']} must be a valid number.") from exc

    if not math.isfinite(val):
        raise GradeConversionError(f"{meta['label']} must be a finite number.")

    min_v = float(meta["min"])
    max_v = float(meta["max"])
    if val < min_v or val > max_v:
        raise GradeConversionError(
            f"{meta['label']} must be between {min_v:g} and {max_v:g}."
        )
    return val


def convert_grade(
    value: Any,
    from_scale: str = "cgpa_10",
    multiplier: Any = DEFAULT_CGPA_MULTIPLIER,
) -> Dict[str, Any]:
    """
    Converts a grade value from `from_scale` (`cgpa_10`, `percentage`, or `gpa_4`)
    into all three scales using the university-specific `multiplier` (default 9.5),
    and returns transparent formula explanations.
    """
    scale_key = normalize_scale_key(from_scale)
    mult = validate_multiplier(multiplier)
    numeric_val = validate_grade_value(value, scale_key)

    if scale_key == "cgpa_10":
        cgpa_10 = round(numeric_val, 2)
        pct = min(100.0, round(numeric_val * mult, 2))
        gpa_4 = round((numeric_val / 10.0) * 4.0, 2)
        formula_parts = [
            f"Percentage = min(100, {numeric_val:g} × {mult:g}) = {pct:.2f}%",
            f"4.0 GPA = ({numeric_val:g} / 10) × 4.0 = {gpa_4:.2f}",
        ]
    elif scale_key == "percentage":
        raw_cgpa = numeric_val / mult
        cgpa_10 = min(10.0, round(raw_cgpa, 2))
        pct = round(numeric_val, 2)
        gpa_4 = round((cgpa_10 / 10.0) * 4.0, 2)
        formula_parts = [
            f"10-pt CGPA = min(10, {numeric_val:g} / {mult:g}) = {cgpa_10:.2f}",
            f"4.0 GPA = ({cgpa_10:.2f} / 10) × 4.0 = {gpa_4:.2f}",
        ]
    else:  # gpa_4
        raw_cgpa = (numeric_val / 4.0) * 10.0
        cgpa_10 = round(raw_cgpa, 2)
        pct = min(100.0, round(raw_cgpa * mult, 2))
        gpa_4 = round(numeric_val, 2)
        formula_parts = [
            f"10-pt CGPA = ({numeric_val:g} / 4.0) × 10 = {cgpa_10:.2f}",
            f"Percentage = min(100, {cgpa_10:.2f} × {mult:g}) = {pct:.2f}%",
        ]

    return {
        "input_value": round(numeric_val, 2),
        "from_scale": scale_key,
        "from_scale_label": SUPPORTED_SCALES[scale_key]["label"],
        "multiplier": mult,
        "multiplier_note": (
            f"University-specific CGPA-to-percentage multiplier ({mult:g}; default is {DEFAULT_CGPA_MULTIPLIER}). "
            "Check your institution's official transcript conversion rule."
        ),
        "converted": {
            "cgpa_10": cgpa_10,
            "percentage": pct,
            "gpa_4": gpa_4,
        },
        "formulas": formula_parts,
        "formula_explanation": " | ".join(formula_parts),
    }


def format_profile_grade_summary(profile: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Computes display conversions from a stored `student_profiles` dict using its
    `grade_value`, `grade_scale`, and `cgpa_multiplier` (falling back to legacy `cgpa`).
    """
    if not isinstance(profile, dict):
        return None

    scale = profile.get("grade_scale") or "cgpa_10"
    raw_val = profile.get("grade_value")
    if raw_val is None:
        raw_val = profile.get("cgpa")
        scale = "cgpa_10"
    if raw_val is None:
        return None

    mult = profile.get("cgpa_multiplier")
    try:
        return convert_grade(raw_val, from_scale=scale, multiplier=mult)
    except GradeConversionError:
        return None
