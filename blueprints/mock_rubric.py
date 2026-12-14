import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.mock_rubric_store import (
    RUBRIC_DIMENSIONS,
    MockRubricError,
    create_mock_interview_scorecard,
    delete_mock_interview_scorecard,
    get_mock_interview_history,
    render_mock_rubric_markdown_report,
)

mock_rubric_bp = Blueprint("mock_rubric", __name__)


def _resolve_rubric_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@mock_rubric_bp.route("/mock-rubric", methods=["GET"])
def mock_rubric_page():
    user_id = _resolve_rubric_user_id()
    history = get_mock_interview_history(user_id=user_id)
    return render_template(
        "mock_rubric.html",
        dimensions=RUBRIC_DIMENSIONS,
        history=history,
    )


@mock_rubric_bp.route("/api/mock-rubric/scorecards", methods=["GET"])
def api_get_mock_scorecards():
    user_id = _resolve_rubric_user_id()
    history = get_mock_interview_history(user_id=user_id)
    return jsonify({"success": True, **history}), 200


@mock_rubric_bp.route("/api/mock-rubric/scorecards", methods=["POST"])
def api_create_mock_scorecard():
    user_id = _resolve_rubric_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        created = create_mock_interview_scorecard(user_id=user_id, payload=payload)
        history = get_mock_interview_history(user_id=user_id)
        return jsonify({"success": True, "scorecard": created, "history": history}), 201
    except MockRubricError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@mock_rubric_bp.route("/api/mock-rubric/scorecards/<scorecard_id>", methods=["DELETE"])
def api_delete_mock_scorecard(scorecard_id: str):
    user_id = _resolve_rubric_user_id()
    deleted = delete_mock_interview_scorecard(user_id=user_id, scorecard_id=scorecard_id)
    if not deleted:
        return jsonify({"success": False, "message": "Mock scorecard not found."}), 404
    history = get_mock_interview_history(user_id=user_id)
    return jsonify({"success": True, "history": history}), 200


@mock_rubric_bp.route("/api/mock-rubric/export.md", methods=["GET"])
def api_export_mock_rubric_markdown():
    user_id = _resolve_rubric_user_id()
    history = get_mock_interview_history(user_id=user_id)
    md_text = render_mock_rubric_markdown_report(history)
    return Response(
        md_text,
        mimetype="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="mock_interview_feedback_report.md"'
        },
    )
