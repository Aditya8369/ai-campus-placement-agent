import re
import uuid
from datetime import date
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.peer_rubric_engine import (
    RUBRIC_DIMENSIONS,
    PeerRubricError,
    delete_peer_rubric_session,
    get_peer_rubric_session_by_id,
    list_peer_rubric_sessions,
    save_peer_rubric_session,
)

peer_rubric_bp = Blueprint("peer_rubric", __name__)


def _resolve_rubric_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@peer_rubric_bp.route("/peer-rubric", methods=["GET"])
def peer_rubric_page():
    user_id = _resolve_rubric_user_id()
    sessions = list_peer_rubric_sessions(user_id=user_id)
    return render_template(
        "peer_rubric.html",
        dimensions=RUBRIC_DIMENSIONS,
        sessions=sessions,
        today_iso=date.today().isoformat(),
    )


@peer_rubric_bp.route("/api/peer-rubric/sessions", methods=["GET"])
def api_list_peer_rubric_sessions():
    user_id = _resolve_rubric_user_id()
    sessions = list_peer_rubric_sessions(user_id=user_id)
    return jsonify({"success": True, "count": len(sessions), "sessions": sessions}), 200


@peer_rubric_bp.route("/api/peer-rubric/sessions", methods=["POST"])
def api_create_peer_rubric_session():
    user_id = _resolve_rubric_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        saved = save_peer_rubric_session(user_id=user_id, payload=payload)
        return jsonify({"success": True, "session": saved}), 201
    except PeerRubricError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@peer_rubric_bp.route("/api/peer-rubric/sessions/<session_id>", methods=["DELETE"])
def api_delete_peer_rubric_session(session_id: str):
    user_id = _resolve_rubric_user_id()
    deleted = delete_peer_rubric_session(user_id=user_id, session_id=session_id)
    if not deleted:
        return jsonify({"success": False, "message": "Scorecard session not found."}), 404
    return jsonify({"success": True}), 200


@peer_rubric_bp.route("/api/peer-rubric/sessions/<session_id>/export.md", methods=["GET"])
def api_export_peer_rubric_markdown(session_id: str):
    user_id = _resolve_rubric_user_id()
    try:
        record = get_peer_rubric_session_by_id(user_id=user_id, session_id=session_id)
        slug = (
            re.sub(r"[^A-Za-z0-9_-]+", "_", record["interviewee_name"]).strip("_")
            or "Candidate"
        )
        return Response(
            record["markdown_summary"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}_Mock_Scorecard.md"'
            },
        )
    except PeerRubricError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
