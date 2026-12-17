"""Plain-language resume parsing warning formatter."""

from __future__ import annotations

from typing import Dict, Iterable, List


PARSING_WARNING_MAP: Dict[str, str] = {
    "scanned_pdf": "Some pages appear to be scanned images with no selectable text.",
    "multi_column": "Multi-column layout detected; section order may be slightly shifted.",
    "missing_contact": "Email or phone number was not detected in the extracted text.",
    "truncated": "The resume exceeded the maximum text length and was trimmed.",
}


def format_resume_parsing_warnings(warning_codes: Iterable[str]) -> List[Dict[str, str]]:
    """Convert internal parsing warning codes into plain-language user warnings."""
    formatted: List[Dict[str, str]] = []
    seen = set()
    for code in warning_codes or []:
        key = str(code).strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        formatted.append(
            {
                "code": key,
                "message": PARSING_WARNING_MAP.get(key, "Some resume content may not have been extracted cleanly."),
            }
        )
    return formatted
