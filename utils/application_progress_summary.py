"""Application progress summary aggregator by stage."""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, Iterable


def summarize_application_progress(applications: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Summarize total applications and counts per stage."""
    counts: Counter[str] = Counter()
    total = 0
    for app in applications or []:
        total += 1
        stage = str(app.get("stage") or "Applied").strip()
        counts[stage] += 1
    return {
        "total": total,
        "by_stage": dict(counts),
        "offers": counts.get("Offer", 0),
        "interviews": counts.get("Interview", 0),
    }
