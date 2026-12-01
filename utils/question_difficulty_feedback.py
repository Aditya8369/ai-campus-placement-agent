"""
Interview Question Difficulty Calibration Screen Subsystem (utils/question_difficulty_feedback.py)
===================================================================================================
Captures student subjective difficulty feedback (too_easy, appropriate, too_difficult)
after answering interview questions, calculates calibration reliability, adjusts the
difficulty rating, and steers future question sequencing. (Issue #818)
"""

from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

VALID_RATINGS = {"too_easy", "appropriate", "too_difficult"}

# In-memory storage for calibration feedback
# _FEEDBACK_STORE[question_id] = [ { student_id, rating, answered_at } ]
_FEEDBACK_STORE: Dict[str, List[Dict[str, Any]]] = {}

# Historical calibration baseline
# _CALIBRATED_QUESTIONS[question_id] = { nominal_difficulty, adjusted_difficulty, sample_count, reliability }
_CALIBRATED_QUESTIONS: Dict[str, Dict[str, Any]] = {
    "q_tree_traversal": {"nominal_difficulty": "Medium", "adjusted_difficulty": "Medium", "sample_count": 0},
    "q_two_sum": {"nominal_difficulty": "Easy", "adjusted_difficulty": "Easy", "sample_count": 0},
    "q_lru_cache": {"nominal_difficulty": "Hard", "adjusted_difficulty": "Hard", "sample_count": 0},
}


def submit_difficulty_feedback(
    question_id: str,
    student_id: str,
    rating: str,
    nominal_difficulty: Optional[str] = "Medium",
) -> Dict[str, Any]:
    """
    Records student feedback on question difficulty and updates the calibrated level.
    """
    if not question_id or not student_id or not rating:
        return {"success": False, "error": "question_id, student_id, and rating are required"}

    normalized_rating = rating.lower().strip()
    if normalized_rating not in VALID_RATINGS:
        return {
            "success": False,
            "error": f"Invalid rating '{rating}'. Must be one of: {list(VALID_RATINGS)}",
        }

    if question_id not in _FEEDBACK_STORE:
        _FEEDBACK_STORE[question_id] = []

    feedback_record = {
        "student_id": student_id,
        "rating": normalized_rating,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }
    _FEEDBACK_STORE[question_id].append(feedback_record)

    # Re-evaluate calibration
    return evaluate_question_calibration(question_id, nominal_difficulty=nominal_difficulty)


def evaluate_question_calibration(
    question_id: str,
    nominal_difficulty: Optional[str] = "Medium",
) -> Dict[str, Any]:
    """
    Analyzes feedback distribution for a question and computes reliability + recommendation.
    """
    feedbacks = _FEEDBACK_STORE.get(question_id, [])
    sample_size = len(feedbacks)

    counts = {"too_easy": 0, "appropriate": 0, "too_difficult": 0}
    for fb in feedbacks:
        counts[fb["rating"]] += 1

    # Reliability rules:
    # < 3 votes => Unreliable / insufficient data
    # High variance (e.g. 50% too_easy and 50% too_difficult) => Bimodal / polarized rating
    # Otherwise => Reliable
    reliability = "insufficient_data"
    reliability_notes = "More student responses needed for accurate calibration."

    adjusted_diff = nominal_difficulty or "Medium"

    if sample_size >= 3:
        easy_pct = counts["too_easy"] / sample_size
        diff_pct = counts["too_difficult"] / sample_size
        appr_pct = counts["appropriate"] / sample_size

        if easy_pct > 0.6:
            adjusted_diff = "Easy" if nominal_difficulty != "Expert" else "Medium"
            reliability = "high"
            reliability_notes = "Students consistently perceive this question as easier than labeled."
        elif diff_pct > 0.6:
            adjusted_diff = "Hard" if nominal_difficulty == "Medium" else "Expert"
            reliability = "high"
            reliability_notes = "Students frequently struggle with this question; consider shifting to Hard."
        elif appr_pct >= 0.5:
            adjusted_diff = nominal_difficulty
            reliability = "high"
            reliability_notes = "Difficulty is well-calibrated and matches candidate expectations."
        elif easy_pct >= 0.35 and diff_pct >= 0.35:
            reliability = "polarized_unreliable"
            reliability_notes = "Polarized responses: questions with divisive ratings may indicate unclear problem wording."
        else:
            reliability = "moderate"
            reliability_notes = "Moderate consensus on difficulty."

    # Next sequence suggestion
    next_action = "maintain"
    if adjusted_diff == "Easy":
        next_action = "serve_harder_followup"
    elif adjusted_diff in ("Hard", "Expert"):
        next_action = "serve_foundational_followup"

    summary = {
        "question_id": question_id,
        "sample_size": sample_size,
        "nominal_difficulty": nominal_difficulty,
        "calibrated_difficulty": adjusted_diff,
        "distribution": counts,
        "reliability": reliability,
        "reliability_explanation": reliability_notes,
        "next_question_sequence_action": next_action,
    }

    _CALIBRATED_QUESTIONS[question_id] = summary

    return {
        "success": True,
        "calibration": summary,
    }


def list_calibrated_questions() -> Dict[str, Any]:
    """
    Returns all calibrated questions and their status.
    """
    return {
        "success": True,
        "questions": list(_CALIBRATED_QUESTIONS.values()),
        "total": len(_CALIBRATED_QUESTIONS),
    }
