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
        "suggestion": "Remove your date of birth or age from the resume header and personal details.",
    },
    {
        "category": "marital_status",
        "label": "Marital Status",
        "pattern": re.compile(
            r"\b(?:marital\s+status\s*[:\-]?\s*\w+|(?:marital\s+)?status\s*[:\-]\s*(?:single|married|unmarried|divorced|widowed)|married|unmarried|divorced|widowed)\b",
            re.IGNORECASE,
        ),
        "why_left_out": (
            "Marital or family status is unrelated to job performance and is left out "
            "to prevent hiring bias."
        ),
        "suggestion": "Remove marital status (e.g., Single/Married/Unmarried) from your resume.",
    },
    {
        "category": "religion",
        "label": "Religion / Caste / Faith",
        "pattern": re.compile(
            r"\b(?:religion|caste|sect|faith|denomination)\s*[:\-]\s*[^\n]+|"
            r"\bcommunity\s*[:\-]\s*(?:hindu|muslim|christian|sikh|jain|buddhist|parsi|jewish|prefer\s+not|general|obc|sc|st)\b",
            re.IGNORECASE,
        ),
        "why_left_out": (
            "Religious or community details are unnecessary on a resume and can "
            "introduce discrimination risk."
        ),
        "suggestion": "Remove religion, caste, or faith disclosures from your resume.",
    },
    {
        "category": "photo",
        "label": "Profile / Passport Photo",
        "pattern": re.compile(
            r"(?:\[\s*(?:passport\s+)?(?:photo(?:graph)?|headshot|picture)\s*\]|"
            r"\b(?:passport\s+(?:size\s+)?photo(?:graph)?|photograph\s+attached|profile\s+photo|candidate\s+photo)\b|"
            r"\b(?:photo|photograph|headshot)\s*[:\-]\s*[^\n]*)",
            re.IGNORECASE,
        ),
        "why_left_out": (
            "Photos can trigger unconscious bias and sometimes confuse automated ATS parsers."
        ),
        "suggestion": "Remove your photograph or photo placeholder unless the employer explicitly requests one.",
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
        "suggestion": "Remove your full street address and keep only your city and state/country.",
    },
]


def detect_unnecessary_personal_details(
    resume_text: str,
    *,
    has_embedded_photo: bool = False,
    dismissed_flag_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Scan resume text (and optional embedded photo indicator) for unnecessary
    personal details. Always returns advice-only, dismissible flags.
    """
    dismissed_set = set(dismissed_flag_ids or [])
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
                    flag_id = f"flag_{cat}_{line_no}"
                    flags.append({
                        "id": flag_id,
                        "category": cat,
                        "label": rule["label"],
                        "line_number": line_no,
                        "location": f"Line {line_no}",
                        "excerpt": excerpt,
                        "why_left_out": rule["why_left_out"],
                        "explanation": rule["why_left_out"],
                        "suggestion": rule["suggestion"],
                        "advisory_only": True,
                        "dismissible": True,
                        "is_dismissed": flag_id in dismissed_set,
                    })

    if has_embedded_photo and "photo" not in seen_categories:
        flag_id = "flag_photo_embedded"
        photo_why = "Photos can trigger unconscious bias and sometimes confuse automated ATS parsers."
        photo_suggestion = "Remove the embedded photo or headshot from your resume PDF."
        flags.append({
            "id": flag_id,
            "category": "photo",
            "label": "Embedded Photo / Image",
            "line_number": None,
            "location": "Document layout (embedded image)",
            "excerpt": "Embedded image detected in resume file",
            "why_left_out": photo_why,
            "explanation": photo_why,
            "suggestion": photo_suggestion,
            "advisory_only": True,
            "dismissible": True,
            "is_dismissed": flag_id in dismissed_set,
        })

    active_count = sum(1 for f in flags if not f["is_dismissed"])

    return {
        "has_flags": len(flags) > 0,
        "has_active_flags": active_count > 0,
        "flag_count": len(flags),
        "active_flag_count": active_count,
        "dismissed_flag_count": len(flags) - active_count,
        "flags": flags,
        "advisory_only": True,
        "blocks_analysis": False,
        "conventions_note": CONVENTIONS_NOTE,
    }
