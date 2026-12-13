"""
International Phone Number Redactor (utils/intl_phone_redactor.py)
==================================================================
Redacts phone numbers with international country-code prefixes (`+91`, `+1`,
`+44`, `00...`), spaces, hyphens, and parentheses before sending resume text
to external AI providers, while preserving non-phone numbers such as years
(2022–2026) and GPAs (#1585).
"""

import re
from typing import Any, Dict

# Matches international numbers like +91 98765 43210, +1 (415) 555-2671,
# +44-20-7946-0958, 0091 9876543210, or 10-digit local numbers.
INTL_PHONE_RE = re.compile(
    r"(?:(?:\+|00)[1-9]\d{0,2}[\s.\-]?)?"
    r"(?:\(\d{2,4}\)[\s.\-]?|\d{2,4}[\s.\-])"
    r"\d{3,5}[\s.\-]?\d{3,5}(?:[\s.\-]?\d{1,4})?"
    r"|\b(?:\+|00)[1-9]\d{7,14}\b"
)

YEAR_RANGE_RE = re.compile(r"^(?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}$")


def redact_international_phones(text: str) -> Dict[str, Any]:
    """
    Replaces international and local phone numbers with `[REDACTED_PHONE]`,
    leaving graduation years and date ranges intact.
    """
    if not text:
        return {"redacted_text": "", "redacted_count": 0}

    count = 0

    def _replace(match: re.Match) -> str:
        nonlocal count
        token = match.group(0).strip()
        if YEAR_RANGE_RE.match(token):
            return match.group(0)
        digits = re.sub(r"\D", "", token)
        if len(digits) < 8:
            return match.group(0)
        count += 1
        return "[REDACTED_PHONE]"

    redacted = INTL_PHONE_RE.sub(_replace, text)
    return {
        "redacted_text": redacted,
        "redacted_count": count,
    }
