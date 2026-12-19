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


@practice_bp.route("/case-practice", methods=["GET"])
def case_practice_view():
    """Renders guided consulting & analytics Case / Guesstimate practice without revealing sample frameworks before submission (#2219)."""
    from utils.case_practice_service import (
        VALID_DIFFICULTIES,
        get_case_practice_summary,
        get_public_cases_list,
    )

    difficulty_filter = (request.args.get("difficulty") or "").strip()
    category_filter = (request.args.get("category") or "").strip()
    cases = get_public_cases_list(
        difficulty=difficulty_filter or None,
        category=category_filter or None,
    )
    summary = get_case_practice_summary()
    return render_template(
        "case_practice.html",
        cases=cases,
        summary=summary,
        difficulty_options=VALID_DIFFICULTIES,
        difficulty_filter=difficulty_filter,
        category_filter=category_filter,
    )


@practice_bp.route("/api/case-practice/cases", methods=["GET"])
def api_case_practice_cases():
    """Returns curated cases with difficulty tags, strictly omitting sample_framework before submission (#2219)."""
    from utils.case_practice_service import get_case_practice_summary, get_public_cases_list

    difficulty = request.args.get("difficulty")
    category = request.args.get("category")
    cases = get_public_cases_list(difficulty=difficulty, category=category)
    return jsonify(
        {
            "success": True,
            "count": len(cases),
            "summary": get_case_practice_summary(),
            "cases": cases,
        }
    ), 200


@practice_bp.route("/api/case-practice/evaluate", methods=["POST"])
def api_case_practice_evaluate():
    """Evaluates clarifying questions, framework structure, and assumptions/arithmetic, revealing sample framework after submit (#2219)."""
    from utils.case_practice_service import evaluate_case_submission
    from utils.input_validator import ValidationError

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    try:
        result = evaluate_case_submission(
            case_id=str(payload.get("case_id") or "").strip(),
            clarifying_questions=payload.get("clarifying_questions", ""),
            framework_structure=payload.get("framework_structure", ""),
            assumptions_and_math=payload.get("assumptions_and_math", ""),
        )
        return jsonify({"success": True, **result}), 200
    except ValidationError as ve:
        return jsonify(ve.to_dict()), 400
    except KeyError as ke:
        return jsonify({"success": False, "error": str(ke)}), 404
