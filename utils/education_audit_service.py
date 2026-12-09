"""Education section completeness, grade-scale consistency, and ordering audit."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set


_EDU_HEADING_RE = re.compile(
    r"(?:^|\n)\s*(?:[#*_\-~=]+\s*)?(?:education|academic\s+background|academics|qualifications)\s*:?\s*\n(.*?)(?:\n\s*(?:[#*_\-~=]+\s*)?(?:skills|technical\s+skills|experience|work\s+experience|projects|certifications|achievements|summary)\b|\Z)",
    re.IGNORECASE | re.DOTALL,
)

_DEGREE_RE = re.compile(
    r"\b(?:b\.?\s*tech|b\.?\s*e\.?|b\.?\s*s\.?|b\.?\s*sc\.?|bca|bachelor(?:'s)?|m\.?\s*tech|m\.?\s*s\.?|m\.?\s*sc\.?|mca|master(?:'s)?|ph\.?\s*d\.?|diploma|higher\s+secondary|secondary|class\s+(?:x|xii|10|12)|12th|10th)\b",
    re.IGNORECASE,
)
_INSTITUTION_RE = re.compile(
    r"\b(?:university|college|institute|school|academy|iit|nit|iiit|bits|polytechnic)\b",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"\b(19\d{2}|20[0-3]\d)\b")
_COURSEWORK_RE = re.compile(
    r"\b(?:relevant\s+coursework|coursework|core\s+courses|subjects)\b|\b(?:data\s+structures|algorithms|dbms|operating\s+systems|computer\s+networks)\b",
    re.IGNORECASE,
)

_CGPA_10_RE = re.compile(
    r"(?:\b\d(?:\.\d{1,2})?\s*/\s*10(?:\.0)?\b|\bcgpa\s*[:\-]?\s*\d(?:\.\d{1,2})?\b|\b\d\.\d{1,2}\s*cgpa\b)",
    re.IGNORECASE,
)
_GPA_4_RE = re.compile(
    r"(?:\b[0-4](?:\.\d{1,2})?\s*/\s*4(?:\.0)?\b|\bgpa\s*[:\-]?\s*[0-4](?:\.\d{1,2})?\b)",
    re.IGNORECASE,
)
_PERCENT_RE = re.compile(
    r"(?:\b\d{2,3}(?:\.\d{1,2})?\s*%|\b\d{2,3}(?:\.\d{1,2})?\s*percent\b)",
    re.IGNORECASE,
)


def extract_education_block(resume_text: str) -> str:
    """Extract the Education section from ``resume_text``, or return ``resume_text`` if already scoped."""
    text = (resume_text or "").strip()
    if not text:
        return ""
    match = _EDU_HEADING_RE.search(text)
    if match:
        return match.group(1).strip()
    return text


def detect_grade_scales(education_text: str) -> List[str]:
    """Detect distinct grade scales present in ``education_text``."""
    scales: List[str] = []
    if _CGPA_10_RE.search(education_text):
        scales.append("cgpa_10")
    if _GPA_4_RE.search(education_text):
        scales.append("gpa_4")
    if _PERCENT_RE.search(education_text):
        scales.append("percentage")
    return scales


def _extract_entry_years(education_text: str) -> List[int]:
    """
    Extract representative graduation/end years per education entry line in display order.
    """
    years: List[int] = []
    for raw_line in education_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        found = [int(y) for y in _YEAR_RE.findall(line)]
        if found:
            # Use the latest year on that line (e.g. '2022 - 2026' -> 2026)
            years.append(max(found))
    return years


def audit_education_section(
    resume_text: str,
    *,
    is_already_education_section: bool = False,
) -> Dict[str, Any]:
    """
    Audit the Education section for completeness, grade-scale consistency,
    and reverse-chronological ordering (most recent first).
    """
    edu_text = (resume_text or "").strip() if is_already_education_section else extract_education_block(resume_text)
    if not edu_text:
        return {
            "status": "missing",
            "has_warnings": True,
            "missing_fields": ["degree_name", "institution", "graduation_year", "grade", "coursework"],
            "scales_found": [],
            "has_inconsistent_scales": False,
            "reverse_chronological": True,
            "warnings": ["No Education section found. Add your degree, institution, graduation year, grade, and relevant coursework."],
        }

    checks = {
        "degree_name": bool(_DEGREE_RE.search(edu_text)),
        "institution": bool(_INSTITUTION_RE.search(edu_text)),
        "graduation_year": bool(_YEAR_RE.search(edu_text)),
        "grade": bool(detect_grade_scales(edu_text)),
        "coursework": bool(_COURSEWORK_RE.search(edu_text)),
    }

    field_labels = {
        "degree_name": "degree name",
        "institution": "institution name",
        "graduation_year": "graduation year",
        "grade": "CGPA or percentage",
        "coursework": "relevant coursework",
    }

    missing_fields = [key for key, present in checks.items() if not present]
    warnings: List[str] = []
    if missing_fields:
        missing_names = ", ".join(field_labels[k] for k in missing_fields)
        warnings.append(f"Missing education detail(s): {missing_names}.")

    scales_found = detect_grade_scales(edu_text)
    has_inconsistent_scales = len(scales_found) > 1
    if has_inconsistent_scales:
        warnings.append(
            f"Inconsistent grade scales detected ({', '.join(scales_found)}). "
            "Use a consistent scale or clearly label each scale."
        )

    entry_years = _extract_entry_years(edu_text)
    reverse_chronological = True
    if len(entry_years) >= 2:
        for idx in range(len(entry_years) - 1):
            if entry_years[idx] < entry_years[idx + 1]:
                reverse_chronological = False
                break
    if not reverse_chronological:
        warnings.append(
            "Put your most recent education first (reverse-chronological order) so recruiters see your latest degree at the top."
        )

    return {
        "status": "complete" if not warnings else "needs_attention",
        "has_warnings": bool(warnings),
        "checks": checks,
        "missing_fields": missing_fields,
        "scales_found": scales_found,
        "has_inconsistent_scales": has_inconsistent_scales,
        "entry_years": entry_years,
        "reverse_chronological": reverse_chronological,
        "warnings": warnings,
    }
