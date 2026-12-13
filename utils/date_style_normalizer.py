"""Resume date style detector and non-destructive normalizer."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple


TARGET_DATE_STYLES: Tuple[str, ...] = (
    "MMM YYYY",
    "MMMM YYYY",
    "MM/YYYY",
    "YYYY-MM",
    "YYYY",
)

_MONTHS_ABBR = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]
_MONTHS_FULL = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

_MONTH_LOOKUP: Dict[str, int] = {}
for idx, (abbr, full) in enumerate(zip(_MONTHS_ABBR, _MONTHS_FULL), start=1):
    _MONTH_LOOKUP[abbr.lower()] = idx
    _MONTH_LOOKUP[full.lower()] = idx
_MONTH_LOOKUP["sept"] = 9

# Combined pattern matching common resume date expressions on a line
_DATE_TOKEN_RE = re.compile(
    r"(?P<full_or_abbr>(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+(?:19|20)\d{2})"
    r"|(?P<yyyy_mm>(?:19|20)\d{2}[-/](?:0?[1-9]|1[0-2]))"
    r"|(?P<mm_yyyy>(?:0?[1-9]|1[0-2])[-/](?:19|20)\d{2})"
    r"|(?P<slash_3>\b\d{1,2}[-/]\d{1,2}[-/](?:19|20)\d{2}\b)"
    r"|(?P<two_digit>\b\d{1,2}[-/]\d{2}\b)"
    r"|(?P<season>\b(?:Spring|Summer|Fall|Autumn|Winter)\s+(?:19|20)\d{2}\b)"
    r"|(?P<year_only>\b(?:19|20)\d{2}\b)",
    re.IGNORECASE,
)


def _format_date(year: int, month: Optional[int], target_style: str) -> Optional[str]:
    if target_style == "YYYY":
        return f"{year:04d}"
    if month is None:
        return None
    if target_style == "MMM YYYY":
        return f"{_MONTHS_ABBR[month - 1]} {year:04d}"
    if target_style == "MMMM YYYY":
        return f"{_MONTHS_FULL[month - 1]} {year:04d}"
    if target_style == "MM/YYYY":
        return f"{month:02d}/{year:04d}"
    if target_style == "YYYY-MM":
        return f"{year:04d}-{month:02d}"
    return None


def _classify_match(match: re.Match[str]) -> Tuple[str, Optional[int], Optional[int], Optional[str]]:
    """
    Return ``(detected_style, year, month, ambiguity_reason)``.
    """
    raw = match.group(0)
    if match.group("full_or_abbr"):
        parts = re.split(r"\s+", raw.replace(".", "").strip())
        m_num = _MONTH_LOOKUP.get(parts[0].lower())
        y_num = int(parts[1])
        style = "MMMM YYYY" if len(parts[0]) > 4 else "MMM YYYY"
        return style, y_num, m_num, None

    if match.group("yyyy_mm"):
        sep = "-" if "-" in raw else "/"
        y_str, m_str = raw.split(sep)
        return f"YYYY{sep}MM", int(y_str), int(m_str), None

    if match.group("mm_yyyy"):
        sep = "-" if "-" in raw else "/"
        m_str, y_str = raw.split(sep)
        return f"MM{sep}YYYY", int(y_str), int(m_str), None

    if match.group("slash_3"):
        sep = "-" if "-" in raw else "/"
        a_str, b_str, y_str = raw.split(sep)
        a_num, b_num, y_num = int(a_str), int(b_str), int(y_str)
        if a_num <= 12 and b_num <= 12 and a_num != b_num:
            return f"DD{sep}MM{sep}YYYY", None, None, "Could be MM/DD/YYYY or DD/MM/YYYY."
        if a_num > 12 and b_num <= 12:
            return f"DD{sep}MM{sep}YYYY", y_num, b_num, None
        if b_num > 12 and a_num <= 12:
            return f"MM{sep}DD{sep}YYYY", y_num, a_num, None
        return f"MM{sep}DD{sep}YYYY", y_num, a_num, None

    if match.group("two_digit"):
        sep = "-" if "-" in raw else "/"
        return f"MM{sep}YY", None, None, "Two-digit numeric date (e.g. MM-YY vs MM-DD) is ambiguous."

    if match.group("season"):
        return "Season YYYY", None, None, "Seasonal date has no exact calendar month."

    if match.group("year_only"):
        return "YYYY", int(raw), None, None

    return "Unknown", None, None, "Unrecognized date format."


def normalize_resume_dates(
    resume_text: str,
    target_style: str = "MMM YYYY",
) -> Dict[str, Any]:
    """
    Detect date styles in ``resume_text``, propose before-and-after changes for
    ``target_style``, and leave ambiguous dates unchanged with flags.
    """
    if target_style not in TARGET_DATE_STYLES:
        return {
            "success": False,
            "error": f"Unsupported target style '{target_style}'. Choose one of: {', '.join(TARGET_DATE_STYLES)}.",
        }

    text = resume_text or ""
    detected_styles: List[str] = []
    seen_styles = set()
    proposed_changes: List[Dict[str, Any]] = []
    ambiguous_dates: List[Dict[str, Any]] = []
    preview_lines: List[str] = []

    for line_num, raw_line in enumerate(text.splitlines(), start=1):
        new_line_parts: List[str] = []
        last_idx = 0

        for match in _DATE_TOKEN_RE.finditer(raw_line):
            start, end = match.span()
            raw_token = match.group(0)
            style, year, month, ambiguity_reason = _classify_match(match)

            if style not in seen_styles:
                seen_styles.add(style)
                detected_styles.append(style)

            new_line_parts.append(raw_line[last_idx:start])

            if ambiguity_reason:
                ambiguous_dates.append({
                    "line": line_num,
                    "found": raw_token,
                    "style": style,
                    "reason": ambiguity_reason,
                })
                new_line_parts.append(raw_token)
            elif year is not None and month is None and target_style != "YYYY":
                ambiguous_dates.append({
                    "line": line_num,
                    "found": raw_token,
                    "style": style,
                    "reason": f"Year-only date '{raw_token}' has no month for '{target_style}' formatting.",
                })
                new_line_parts.append(raw_token)
            elif year is not None:
                formatted = _format_date(year, month, target_style)
                if formatted and formatted != raw_token:
                    proposed_changes.append({
                        "line": line_num,
                        "before": raw_token,
                        "after": formatted,
                    })
                    new_line_parts.append(formatted)
                else:
                    new_line_parts.append(raw_token)
            else:
                new_line_parts.append(raw_token)

            last_idx = end

        new_line_parts.append(raw_line[last_idx:])
        preview_lines.append("".join(new_line_parts))

    copy_lines = [
        f"Line {c['line']}: {c['before']} -> {c['after']}"
        for c in proposed_changes
    ]
    for amb in ambiguous_dates:
        copy_lines.append(f"Line {amb['line']}: [CHECK AMBIGUOUS] {amb['found']} ({amb['reason']})")

    return {
        "success": True,
        "target_style": target_style,
        "detected_styles": detected_styles,
        "has_mixed_styles": len(detected_styles) > 1,
        "proposed_changes": proposed_changes,
        "ambiguous_dates": ambiguous_dates,
        "preview_text": "\n".join(preview_lines),
        "copy_text": "\n".join(copy_lines),
    }
