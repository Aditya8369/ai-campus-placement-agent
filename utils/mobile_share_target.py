"""Helpers for parsing mobile share-target payloads containing job descriptions."""

from __future__ import annotations

from typing import Dict


def parse_shared_job_payload(title: str = "", text: str = "", url: str = "") -> Dict[str, object]:
    """Normalize shared title/text/url fields from a mobile share intent."""
    clean_title = (title or "").strip()
    clean_text = (text or "").strip()
    clean_url = (url or "").strip()
    if not clean_text and not clean_url:
        return {"ok": False, "error": "Shared payload must include text or a URL."}
    return {
        "ok": True,
        "title": clean_title or "Shared Job",
        "text": clean_text,
        "url": clean_url,
    }
