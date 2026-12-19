"""Helpers for browser context-menu actions on selected job-description text."""

from __future__ import annotations

from typing import Dict


def build_context_menu_action(selected_text: str, page_url: str = "", *, max_chars: int = 8000) -> Dict[str, object]:
    """Build a structured action payload from browser-selected job text."""
    text = (selected_text or "").strip()
    if not text:
        return {"ok": False, "error": "No text selected."}
    truncated = len(text) > max_chars
    if truncated:
        text = text[:max_chars].rstrip()
    return {
        "ok": True,
        "action": "analyze_selection",
        "text": text,
        "source_url": (page_url or "").strip(),
        "truncated": truncated,
    }
