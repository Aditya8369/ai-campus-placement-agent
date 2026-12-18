"""Interview feedback report builder aggregating per-question evaluations."""

from __future__ import annotations

from typing import Any, Dict, List


def build_interview_feedback_report(
    session_id: str,
    role: str,
    question_scores: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build a structured interview feedback report from question evaluations."""
    items = list(question_scores or [])
    scores = [float(q.get("score", 0)) for q in items]
    avg = round(sum(scores) / len(scores), 1) if scores else 0.0
    return {
        "session_id": session_id,
        "role": role,
        "total_questions": len(items),
        "average_score": avg,
        "questions": items,
    }
