"""Personalized preparation dashboard aggregator."""

from __future__ import annotations

from typing import Any, Dict, List


def build_personalized_prep_dashboard(
    target_role: str,
    ats_score: int,
    pending_tasks: List[str],
    upcoming_deadlines: int = 0,
) -> Dict[str, Any]:
    """Assemble personalized dashboard summary from existing student data."""
    return {
        "target_role": (target_role or "General Placement").strip(),
        "ats_score": max(0, min(100, int(ats_score))),
        "pending_tasks_count": len(pending_tasks or []),
        "top_tasks": list((pending_tasks or [])[:3]),
        "upcoming_deadlines": max(0, int(upcoming_deadlines)),
    }
