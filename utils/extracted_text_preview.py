"""Extracted resume text preview builder prior to running AI analysis."""

from __future__ import annotations

from typing import Any, Dict


def build_extracted_text_preview(extracted_text: str, max_preview_chars: int = 1200) -> Dict[str, Any]:
    """Return a clean preview of extracted resume text for user confirmation."""
    text = (extracted_text or "").strip()
    words = text.split()
    is_truncated = len(text) > max_preview_chars
    preview = text[:max_preview_chars] + ("..." if is_truncated else "")
    return {
        "preview_text": preview,
        "total_chars": len(text),
        "word_count": len(words),
        "is_truncated": is_truncated,
        "can_edit": True,
    }
