"""Focused job-description extraction helpers for supported job portals."""

from __future__ import annotations

import re
from typing import Dict, List


_SUPPORTED_SELECTORS: Dict[str, List[str]] = {
    "linkedin": [".description__text", ".jobs-description-content__text", ".show-more-less-html__markup"],
    "naukri": [".styles_JDC__dang-inner-html__h0K4t", ".job-desc", ".dang-inner-html"],
    "internshala": [".text-container", ".internship_details", ".job_description"],
}


def get_portal_selectors(portal: str) -> List[str]:
    """Return ordered CSS selectors for a supported job portal."""
    return list(_SUPPORTED_SELECTORS.get((portal or "").strip().lower(), []))


def extract_clean_job_description(raw_text: str, *, max_chars: int = 12000) -> Dict[str, object]:
    """Normalize extracted job-description text and enforce a safe length limit."""
    cleaned = re.sub(r"\r\n?", "\n", raw_text or "")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    if not cleaned:
        return {"ok": False, "text": "", "truncated": False, "error": "No job description text found."}

    truncated = False
    if max_chars > 0 and len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars].rstrip()
        truncated = True

    return {
        "ok": True,
        "text": cleaned,
        "truncated": truncated,
        "char_count": len(cleaned),
    }
