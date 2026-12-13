"""
Analysis Record Ownership Guard (utils/analysis_ownership_guard.py)
===================================================================
Prevents Insecure Direct Object Reference (IDOR) attacks by verifying that
the signed-in student owns the requested analysis record before returning,
exporting, or deleting it, and returning uniform 404/403 responses without
leaking whether another user's record ID exists (#1583).
"""

from typing import Any, Dict, Optional


def fetch_owned_analysis(
    records_by_id: Dict[str, Dict[str, Any]],
    analysis_id: str,
    current_student_id: Optional[str],
) -> Dict[str, Any]:
    """
    Looks up `analysis_id` and enforces strict ownership against `current_student_id`.
    Returns a uniform not-found/access-denied error when the record belongs
    to another user so attackers cannot enumerate IDs.
    """
    if not current_student_id:
        return {
            "authorized": False,
            "status_code": 401,
            "error": "Authentication required to access analysis records.",
            "record": None,
        }

    rec = records_by_id.get(str(analysis_id))
    if not rec or rec.get("student_id") != current_student_id:
        return {
            "authorized": False,
            "status_code": 404,
            "error": "Analysis record not found.",
            "record": None,
        }

    return {
        "authorized": True,
        "status_code": 200,
        "record": dict(rec),
    }
