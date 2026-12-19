"""Resume claim evidence checker."""

from __future__ import annotations

import re
from typing import Dict, List

_METRIC_RE = re.compile(r"(\d+%|\$\d+|\b\d+x\b|\b\d{2,}\b)")


def review_resume_claims(bullets: List[str]) -> List[Dict[str, object]]:
    """Review bullet points and flag claims that lack numeric evidence."""
    results: List[Dict[str, object]] = []
    for bullet in bullets:
        text = (bullet or "").strip()
        if not text:
            continue
        has_metric = bool(_METRIC_RE.search(text))
        results.append({
            "bullet": text,
            "has_evidence": has_metric,
            "prompt": None if has_metric else "Consider adding a metric, scope, or concrete outcome.",
        })
    return results
