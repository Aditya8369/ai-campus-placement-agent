"""
Customizable Dashboard Card Layout Blueprint (#2382)
====================================================
Exposes per-student dashboard card visibility and ordering endpoints plus a
dedicated settings/preview page at `/dashboard-layout`, supporting keyboard and
pointer reordering and reset-to-default across sessions.
"""

from __future__ import annotations

import uuid

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from utils.dashboard_layout_service import (
    DashboardLayoutError,
    get_dashboard_layout,
    reset_dashboard_layout,
    save_dashboard_layout,
)

dashboard_layout_bp = Blueprint("dashboard_layout", __name__)


def _resolve_student_id() -> str:
    uid = (
        flask_session.get("user_id")
        or getattr(g, "user_id", None)
        or flask_session.get("student_id")
    )
    if uid and str(uid).strip():
        return str(uid).strip()
    generated = f"student-{uuid.uuid4().hex[:12]}"
    flask_session["user_id"] = generated
    return generated


@dashboard_layout_bp.route("/dashboard-layout", methods=["GET"])
def dashboard_layout_page():
    """Render the dashboard card visibility and keyboard/pointer ordering workspace."""
    student_id = _resolve_student_id()
    layout = get_dashboard_layout(student_id=student_id, session_store=flask_session)
    return render_template("dashboard_layout.html", layout=layout)


@dashboard_layout_bp.route("/api/dashboard/layout", methods=["GET"])
def api_get_dashboard_layout():
    """Return current student's merged dashboard card order and visibility."""
    student_id = _resolve_student_id()
    layout = get_dashboard_layout(student_id=student_id, session_store=flask_session)
    return jsonify({"success": True, "layout": layout}), 200


@dashboard_layout_bp.route("/api/dashboard/layout", methods=["POST", "PUT"])
def api_save_dashboard_layout():
    """Persist custom dashboard card order and hidden cards for the active student."""
    student_id = _resolve_student_id()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"success": False, "message": "JSON object payload is required."}), 400

    order_ids = payload.get("order_ids")
    if order_ids is None:
        order_ids = payload.get("order") or []
    hidden_ids = payload.get("hidden_ids")
    if hidden_ids is None:
        hidden_ids = payload.get("hidden") or []

    try:
        layout = save_dashboard_layout(
            student_id=student_id,
            order_ids=order_ids,
            hidden_ids=hidden_ids,
            session_store=flask_session,
        )
        return jsonify({"success": True, "layout": layout}), 200
    except DashboardLayoutError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@dashboard_layout_bp.route("/api/dashboard/layout/reset", methods=["POST"])
def api_reset_dashboard_layout():
    """Reset the student's dashboard card layout back to defaults."""
    student_id = _resolve_student_id()
    layout = reset_dashboard_layout(student_id=student_id, session_store=flask_session)
    return jsonify({"success": True, "reset": True, "layout": layout}), 200
