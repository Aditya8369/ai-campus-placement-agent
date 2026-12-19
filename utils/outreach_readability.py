"""Deterministic readability checklist for student outreach drafts."""

from __future__ import annotations

from typing import Dict, List


def check_outreach_readability(draft: str) -> Dict[str, object]:
    """Evaluate draft length, paragraph size, generic greetings, and clarity cues."""
    text = (draft or "").strip()
    words = text.split()
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    suggestions: List[str] = []

    if len(words) < 30:
        suggestions.append("Draft is very short; add a clear purpose and context.")
    if len(words) > 250:
        suggestions.append("Draft is long; consider trimming to under 250 words.")
    if any(len(p.split()) > 100 for p in paragraphs):
        suggestions.append("Break long paragraphs into shorter blocks for readability.")
    lower = text.lower()
    if lower.startswith("dear sir/madam") or lower.startswith("to whom it may concern"):
        suggestions.append("Replace generic greeting with a specific name or team.")

    return {"word_count": len(words), "paragraph_count": len(paragraphs), "suggestions": suggestions}
