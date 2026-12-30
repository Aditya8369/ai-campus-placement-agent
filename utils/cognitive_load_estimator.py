"""Cognitive-load estimator for optimizing practice session difficulty."""
from __future__ import annotations

from typing import Dict


def estimate_cognitive_load(
    error_rate: float,
    avg_response_seconds: float,
    session_minutes: int,
) -> Dict[str, object]:
    load = max(0.0, min(1.0, error_rate)) * 50.0
    load += min(30.0, max(0.0, avg_response_seconds) * 0.5)
    load += min(20.0, max(0, session_minutes - 30) * 0.5)
    score = int(round(min(100.0, load)))
    rec = "take_short_break" if score >= 75 else ("maintain_pace" if score >= 40 else "increase_difficulty")
    return {"cognitive_load_score": score, "recommendation": rec}
