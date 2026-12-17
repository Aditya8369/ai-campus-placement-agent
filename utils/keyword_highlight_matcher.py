"""Boundary-safe keyword matching for hyphenated and punctuated terms.

Matches terms like 'full-stack', 'full stack', 'Node.js', and 'CI/CD'
consistently without matching unrelated substrings or altering the original
displayed resume text.
"""

from __future__ import annotations

import re
from typing import List, Tuple


def compile_punctuation_aware_pattern(keyword: str) -> re.Pattern[str]:
    """Compile a boundary-aware regex allowing hyphen/space/dot variants."""
    cleaned = (keyword or "").strip()
    tokens = [re.escape(part) for part in re.split(r"[\s\-]+", cleaned) if part]
    if not tokens:
        raise ValueError("keyword must be non-empty.")
    body = r"[\s\-]+".join(tokens)
    return re.compile(rf"(?<![A-Za-z0-9_]){body}(?![A-Za-z0-9_])", re.IGNORECASE)


def find_keyword_highlight_spans(text: str, keyword: str) -> List[Tuple[int, int, str]]:
    """Return (start, end, matched_text) spans without modifying `text`."""
    if not text or not keyword or not keyword.strip():
        return []
    pattern = compile_punctuation_aware_pattern(keyword)
    return [(m.start(), m.end(), m.group(0)) for m in pattern.finditer(text)]
