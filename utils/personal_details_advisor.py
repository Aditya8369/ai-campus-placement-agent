"""
Personal Details Advisor (utils/personal_details_advisor.py)
============================================================
Detects unnecessary personal details on resumes (date of birth, marital status,
religion, photo, full home address) and shows where they appear with brief,
non-blocking advice. Conventions differ by country and employer.
"""

import re
from typing import Any, Dict, List, Optional

CONVENTIONS_NOTE = (
    "Advice only — this never blocks your analysis. Resume conventions differ by "
    "country and employer (for example, photos or dates of birth are expected in "
    "some regions, while global tech employers and US/UK firms discourage them)."
)

_RULES = [
    {
        "category": "date_of_birth",
        "label": "Date of Birth / Age",
        "pattern": re.compile(
            r"\b(?:date\s+of\s+birth|d\.?\s*o\.?\s*b\.?|birth\s*date|born\s+on)\b\s*[:\-]?\s*[^\n]*",
            re.IGNORECASE,
        ),
        "why_left_out": (
            "Age or date of birth is rarely needed for hiring and can expose you to "
            "unconscious age bias or identity theft."
        ),
    },
    {
        "category": "marital_status",
        "label": "Marital Status",
        "pattern": re.compile(
            r"\b(?:marital\s+status\s*[:\-]?\s*\w+|(?:status\s*[:\-]\s*)?(?:married|unmarried|divorced|widowed))\b",
            re.IGNORECASE,
        ),
        "why_left_out": (
            "Marital or family status is unrelated to job performance and is left out "
            "to prevent hiring bias."
        ),
    },
    {
        "category": "religion",
        "label": "Religion / Caste / Faith",
        "pattern": re.compile(
            r"\b(?:religion|caste|community|sect|faith)\s*[:\-]\s*[^\n]+",
            re.IGNORECASE,
        ),
        "why_left_out": (
            "Religious or community details are unnecessary on a resume and can "
            "introduce discrimination risk."
        ),
    },
    {
        "category": "photo",
        "label": "Profile / Passport Photo",
        "pattern": re.compile(
            r"(?:\[\s*(?:photo|headshot|picture)\s*\]|\b(?:passport\s+(?:size\s+)?photo|photograph\s+attached|profile\s+photo)\b)",
            re.IGNORECASE,
        ),
        "why_left_out": (
            "Photos can trigger unconscious bias and sometimes confuse automated ATS parsers."
        ),
    },
    {
        "category": "full_home_address",
        "label": "Full Home Address",
        "pattern": re.compile(
            r"\b(?:permanent\s+address|residential\s+address|home\s+address|full\s+address)\s*[:\-]\s*[^\n]+|"
            r"\baddress\s*[:\-]\s*[^\n]*(?:\d{5,6}|street|st\.|road|rd\.|lane|apt|flat|house\s+no)[^\n]*",
            re.IGNORECASE,
        ),
        "why_left_out": (
            "Listing a full street address creates unnecessary privacy risk; city and "
            "state/country are usually enough."
        ),
    },
]


def detect_unnecessary_personal_details(
    resume_text: str,
    *,
    has_embedded_photo: bool = False,
) -> Dict[str, Any]:
    """
    Scan resume text (and optional embedded photo indicator) for unnecessary
    personal details. Always returns advice-only, dismissible flags.
    """
    flags: List[Dict[str, Any]] = []
    seen_categories = set()

    if resume_text and isinstance(resume_text, str):
        for line_no, raw_line in enumerate(resume_text.splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            for rule in _RULES:
                cat = rule["category"]
                if cat in seen_categories:
                    continue
                match = rule["pattern"].search(line)
                if match:
                    seen_categories.add(cat)
                    excerpt = match.group(0).strip()
                    if len(excerpt) > 100:
                        excerpt = excerpt[:97] + "..."
                    flags.append({
                        "id": f"flag_{cat}_{line_no}",
                        "category": cat,
                        "label": rule["label"],
                        "line_number": line_no,
                        "location": f"Line {line_no}",
                        "excerpt": excerpt,
                        "why_left_out": rule["why_left_out"],
                        "advisory_only": True,
                        "dismissible": True,
                    })

    if has_embedded_photo and "photo" not in seen_categories:
        flags.append({
            "id": "flag_photo_embedded",
            "category": "photo",
            "label": "Embedded Photo / Image",
            "line_number": None,
            "location": "Document layout (embedded image)",
            "excerpt": "Embedded image detected in resume file",
            "why_left_out": (
                "Photos can trigger unconscious bias and sometimes confuse automated ATS parsers."
            ),
            "advisory_only": True,
            "dismissible": True,
        })

    return {
        "has_flags": len(flags) > 0,
        "flag_count": len(flags),
        "flags": flags,
        "advisory_only": True,
        "blocks_analysis": False,
        "conventions_note": CONVENTIONS_NOTE,
    }
