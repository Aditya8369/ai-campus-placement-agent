"""
Practice feature area routes & endpoints (#2081).
Groups candidate practice history and cross-feature practice hub routes cleanly.
"""

from flask import Blueprint, jsonify, render_template, request, session as flask_session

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


@practice_bp.route("/extempore", methods=["GET"])
def extempore_practice_view():
    """Renders 1-minute Extempore Speaking Practice with 30s thinking + 60s speaking timers (#2215)."""
    from utils.extempore_practice_service import (
        get_random_extempore_topic,
        get_topics_catalog_summary,
        list_extempore_attempts,
    )

    student_id = flask_session.get("user_id") or "default_student"
    selected_category = (request.args.get("category") or "").strip()
    catalog = get_topics_catalog_summary(category=selected_category or None)
    initial_topic = get_random_extempore_topic(category=selected_category or None)
    attempts = list_extempore_attempts(student_id=str(student_id), limit=20)
    return render_template(
        "extempore_practice.html",
        catalog=catalog,
        initial_topic=initial_topic,
        selected_category=selected_category,
        attempts=attempts,
    )


@practice_bp.route("/api/extempore/topics", methods=["GET"])
def api_extempore_topics():
    """Lists extempore topic categories and topics filtered optionally by category (#2215)."""
    from utils.extempore_practice_service import get_topics_catalog_summary

    category = (request.args.get("category") or "").strip() or None
    return jsonify({"success": True, **get_topics_catalog_summary(category=category)}), 200


@practice_bp.route("/api/extempore/topic", methods=["GET"])
def api_extempore_random_topic():
    """Returns a random extempore topic from the selected category (#2215)."""
    from utils.extempore_practice_service import get_random_extempore_topic

    category = (request.args.get("category") or "").strip() or None
    exclude_id = (request.args.get("exclude_id") or "").strip() or None
    try:
        topic = get_random_extempore_topic(category=category, exclude_id=exclude_id)
        return jsonify({"success": True, "topic": topic}), 200
    except KeyError as ke:
        return jsonify({"success": False, "error": str(ke)}), 404


@practice_bp.route("/api/extempore/evaluate", methods=["POST"])
def api_extempore_evaluate():
    """Evaluates spoken or typed extempore response across structure, filler words, and pace (#2215)."""
    from utils.extempore_practice_service import evaluate_extempore_attempt
    from utils.input_validator import ValidationError

    student_id = flask_session.get("user_id") or "default_student"
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    try:
        res = evaluate_extempore_attempt(
            student_id=str(student_id),
            topic_id=str(payload.get("topic_id") or "").strip(),
            transcript=payload.get("transcript", ""),
            duration_seconds=payload.get("duration_seconds", 60),
            input_mode=str(payload.get("input_mode") or "typed"),
        )
        return jsonify({"success": True, **res}), 200
    except ValidationError as ve:
        return jsonify(ve.to_dict()), 400
    except KeyError as ke:
        return jsonify({"success": False, "error": str(ke)}), 404


@practice_bp.route("/api/extempore/attempts", methods=["GET"])
def api_extempore_attempts():
    """Lists saved extempore practice attempts for the current student (#2215)."""
    from utils.extempore_practice_service import list_extempore_attempts

    student_id = flask_session.get("user_id") or "default_student"
    category = (request.args.get("category") or "").strip() or None
    attempts = list_extempore_attempts(student_id=str(student_id), category=category)
    return jsonify({"success": True, "count": len(attempts), "attempts": attempts}), 200
