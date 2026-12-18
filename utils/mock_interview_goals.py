"""Mock interview performance goal tracking helpers."""

from __future__ import annotations

from typing import Any, Dict


def evaluate_interview_goal_progress(
    completed_sessions: int,
    target_sessions: int,
    average_score: float,
    target_score: float = 8.0,
) -> Dict[str, Any]:
    """Compute progress toward mock interview count and score goals."""
    sessions_pct = min(100, int(round((completed_sessions / max(1, target_sessions)) * 100)))
    score_met = float(average_score) >= float(target_score)
    return {
        "completed_sessions": int(completed_sessions),
        "target_sessions": int(target_sessions),
        "sessions_progress_percent": sessions_pct,
        "average_score": round(float(average_score), 1),
        "target_score": float(target_score),
        "score_goal_met": score_met,
    }
