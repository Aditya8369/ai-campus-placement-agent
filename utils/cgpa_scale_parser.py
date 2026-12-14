"""
Resume CGPA & Percentage Scale Parser (#1796)
=============================================
Extracts CGPA / GPA (scales 4, 5, 10 or unstated) and percentage values from
resume text, flags out-of-range values, and warns on mixed or missing scales.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple


SUPPORTED_CGPA_SCALES = (4.0, 5.0, 10.0)

# Prefixed GPA/CGPA: "CGPA: 8.5/10", "GPA = 3.4 / 4.0", "CGPA: 8.5", "CGPA: -1.2/10"
_PREFIXED_GPA_RE = re.compile(
    r"\b(?P<label>CGPA|GPA|SGPA)\s*[:=\-]?\s*(?P<val>-?\d+(?:\.\d+)?)(?:\s*/\s*(?P<scale>-?\d+(?:\.\d+)?))?\b",
    re.IGNORECASE,
)

# Suffix GPA/CGPA: "8.5 CGPA", "8.5/10 CGPA", "3.4 / 4.0 GPA"
_SUFFIXED_GPA_RE = re.compile(
    r"(?<!\d)(?P<val>-?\d+(?:\.\d+)?)(?:\s*/\s*(?P<scale>\d+(?:\.\d+)?))?\s+(?P<label>CGPA|GPA|SGPA)\b",
    re.IGNORECASE,
)

# Standalone explicit CGPA ratios using standard scales 4, 5, or 10 (e.g., "8.5/10", "3.4/4", "4.2/5.0")
_STANDALONE_RATIO_RE = re.compile(
    r"(?<![\w/.-])(?P<val>-?\d+(?:\.\d+)?)\s*/\s*(?P<scale>(?:10|4|5)(?:\.0+)?)(?![\w/.-])"
)

# Percentage pattern (e.g., "85%", "85.5 %", "105%", "-5%")
_PERCENT_RE = re.compile(
    r"(?<![\w.])(?P<val>-?\d+(?:\.\d+)?)\s*%"
)

_IMPACT_BEFORE_RE = re.compile(
    r"\b(?:by|over|about|around|up\s+to|nearly|almost|than)\s*$",
    re.IGNORECASE,
)
_IMPACT_AFTER_RE = re.compile(
    r"^\s*(?:increase|boost|improvement|improved|growth|reduction|reduced|faster|latency|decrease|savings|accuracy|uptime|conversion)\b",
    re.IGNORECASE,
)


def _spans_overlap(span: Tuple[int, int], existing: List[Tuple[int, int]]) -> bool:
    s1, e1 = span
    return any(not (e1 <= s2 or s1 >= e2) for s2, e2 in existing)


def _classify_scale_label(scale: Optional[float], scale_type: str) -> str:
    if scale_type == "percentage":
        return "percentage (100%)"
    if scale is None:
        return "unspecified"
    if float(scale).is_integer():
        return f"/{int(scale)}"
    return f"/{scale}"


def extract_academic_scores(text: str) -> List[Dict[str, Any]]:
    """
    Extracts CGPA/GPA and percentage entries from resume text along with stated scales
    and range validation status.
    """
    if not text or not text.strip():
        return []

    parsed_items: List[Dict[str, Any]] = []

    for line_num, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        matched_spans: List[Tuple[int, int]] = []

        # 1. Prefixed GPA/CGPA matches
        for m in _PREFIXED_GPA_RE.finditer(line):
            span = m.span()
            matched_spans.append(span)
            val = float(m.group("val"))
            scale = float(m.group("scale")) if m.group("scale") is not None else None
            _append_gpa_entry(parsed_items, m.group(0), val, scale, line, line_num)

        # 2. Suffixed GPA/CGPA matches ("8.5 CGPA", "8.5/10 CGPA")
        for m in _SUFFIXED_GPA_RE.finditer(line):
            span = m.span()
            if _spans_overlap(span, matched_spans):
                continue
            matched_spans.append(span)
            val = float(m.group("val"))
            scale = float(m.group("scale")) if m.group("scale") is not None else None
            _append_gpa_entry(parsed_items, m.group(0), val, scale, line, line_num)

        # 3. Standalone explicit ratio on 4/5/10 scale ("8.5/10", "3.4/4", "4.3/5")
        for m in _STANDALONE_RATIO_RE.finditer(line):
            span = m.span()
            if _spans_overlap(span, matched_spans):
                continue
            matched_spans.append(span)
            val = float(m.group("val"))
            scale = float(m.group("scale"))
            _append_gpa_entry(parsed_items, m.group(0), val, scale, line, line_num)

        # 4. Percentages ("85%", "92.5%"), filtering out resume impact bullet metrics
        for m in _PERCENT_RE.finditer(line):
            span = m.span()
            if _spans_overlap(span, matched_spans):
                continue
            before_ctx = line[:span[0]]
            after_ctx = line[span[1]:]
            if _IMPACT_BEFORE_RE.search(before_ctx) or _IMPACT_AFTER_RE.search(after_ctx):
                continue
            matched_spans.append(span)
            val = float(m.group("val"))
            in_range = 0.0 <= val <= 100.0
            reason = None if in_range else f"Percentage value {val}% is outside valid 0-100% range."
            parsed_items.append(
                {
                    "raw": m.group(0).strip(),
                    "value": val,
                    "scale": 100.0,
                    "scale_label": "percentage (100%)",
                    "scale_type": "percentage",
                    "scale_stated": True,
                    "in_range": in_range,
                    "out_of_range_reason": reason,
                    "line": line,
                    "line_number": line_num,
                }
            )

    return parsed_items


def _append_gpa_entry(
    out: List[Dict[str, Any]],
    raw: str,
    val: float,
    scale: Optional[float],
    line: str,
    line_num: int,
) -> None:
    if scale is not None:
        if scale <= 0:
            in_range = False
            reason = f"Scale '{scale}' must be positive."
        elif val < 0.0 or val > scale:
            in_range = False
            reason = f"Score {val} is out of range for the /{scale:g} scale."
        else:
            in_range = True
            reason = None
    else:
        # Without a stated scale, values < 0 or > 10 cannot fit any standard GPA scale (4, 5, 10)
        if val < 0.0 or val > 10.0:
            in_range = False
            reason = f"CGPA value {val} is out of range for standard GPA scales (up to 10)."
        else:
            in_range = True
            reason = None

    out.append(
        {
            "raw": raw.strip(),
            "value": val,
            "scale": scale,
            "scale_label": _classify_scale_label(scale, "cgpa"),
            "scale_type": "cgpa",
            "scale_stated": scale is not None,
            "in_range": in_range,
            "out_of_range_reason": reason,
            "line": line,
            "line_number": line_num,
        }
    )


def analyze_cgpa_and_percentages(text: str) -> Dict[str, Any]:
    """
    Parses academic grades/percentages from `text` and emits structured warnings
    for out-of-range scores, missing GPA scales, and mixed grading scales.
    """
    scores = extract_academic_scores(text)
    warnings: List[Dict[str, Any]] = []
    out_of_range_flags: List[Dict[str, Any]] = []

    for item in scores:
        if not item["in_range"]:
            flag = {
                "type": "out_of_range",
                "severity": "high",
                "raw": item["raw"],
                "value": item["value"],
                "scale": item["scale"],
                "line": item["line"],
                "line_number": item["line_number"],
                "message": item["out_of_range_reason"],
            }
            out_of_range_flags.append(flag)
            warnings.append(flag)

        if item["scale_type"] == "cgpa" and not item["scale_stated"]:
            warnings.append(
                {
                    "type": "missing_scale",
                    "severity": "medium",
                    "raw": item["raw"],
                    "value": item["value"],
                    "scale": None,
                    "line": item["line"],
                    "line_number": item["line_number"],
                    "message": (
                        f"Score '{item['raw']}' does not state its scale (e.g., /10, /5, or /4). "
                        "Please state the scale explicitly for recruiters and eligibility checks."
                    ),
                }
            )

    stated_scales = sorted({item["scale_label"] for item in scores if item["scale_stated"]})
    has_mixed_scales = len(stated_scales) > 1
    if has_mixed_scales:
        warnings.append(
            {
                "type": "mixed_scales",
                "severity": "medium",
                "scales": stated_scales,
                "message": (
                    f"Resume mixes multiple grading scales ({', '.join(stated_scales)}). "
                    "Please state the scale consistently on each academic score so recruiters "
                    "and eligibility checks can compare them accurately."
                ),
            }
        )

    return {
        "scores": scores,
        "count": len(scores),
        "stated_scales": stated_scales,
        "has_mixed_scales": has_mixed_scales,
        "has_missing_scale": any(not item["scale_stated"] for item in scores),
        "has_out_of_range": len(out_of_range_flags) > 0,
        "out_of_range_flags": out_of_range_flags,
        "warnings": warnings,
    }
