import uuid
from flask import Blueprint, jsonify, render_template, request, session

from utils.open_source_starter import (
    OpenSourceStarterError,
    get_student_starter_state,
    toggle_checklist_item,
)

open_source_starter_bp = Blueprint("open_source_starter", __name__)


def _resolve_starter_student_id() -> str:
    sid = session.get("user_id") or session.get("student_id")
    if sid:
        return str(sid)
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@open_source_starter_bp.route("/open-source-starter", methods=["GET"])
def open_source_starter_page():
    """Renders the step-by-step Open-Source Contribution Starter Path page (#1956)."""
    student_id = _resolve_starter_student_id()
    guide = get_student_starter_state(student_id)
    return render_template("open_source_starter.html", guide=guide)


@open_source_starter_bp.route("/api/open-source-starter", methods=["GET"])
def api_get_open_source_starter():
    """Returns curated guide data and saved checklist progress for the current student."""
    student_id = _resolve_starter_student_id()
    guide = get_student_starter_state(student_id)
    return jsonify({"success": True, "guide": guide}), 200


@open_source_starter_bp.route("/api/open-source-starter/checklist", methods=["POST"])
def api_toggle_open_source_checklist():
    """Toggles and persists a checklist item tick-off for the current student."""
    student_id = _resolve_starter_student_id()
    payload = request.get_json(silent=True) or {}
    item_id = payload.get("item_id", "")
    completed = payload.get("completed", True)
    if isinstance(completed, str):
        completed = completed.strip().lower() in ("true", "1", "yes", "on")

    try:
        updated = toggle_checklist_item(
            student_id=student_id,
            item_id=item_id,
            completed=bool(completed),
        )
        return jsonify({"success": True, "guide": updated}), 200
    except OpenSourceStarterError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
