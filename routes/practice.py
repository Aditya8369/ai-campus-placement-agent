"""
Practice feature area routes & endpoints (#2081).
Groups candidate practice history and cross-feature practice hub routes cleanly.
"""

from flask import Blueprint, jsonify, session as flask_session

from utils.topic_practice_service import get_student_practice_history

practice_bp = Blueprint("practice", __name__)


@practice_bp.route("/api/interview/practice/history", methods=["GET"])
def api_practice_history():
    """Retrieves chronological practice session history for the logged-in student."""
    student_id = flask_session.get("user_id") or "default_student"
    history = get_student_practice_history(student_id)
    return jsonify({
        "status": "success",
        "student_id": student_id,
        "total_sessions": len(history),
        "history": history,
    }), 200
