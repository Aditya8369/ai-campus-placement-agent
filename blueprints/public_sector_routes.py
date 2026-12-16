"""
Public-Sector Exam Routes Blueprint (#1954)
===========================================
Provides an overview of PSU (GATE-based), SSC, and Bank exam recruitment
routes with stages, eligibility, subjects, official source links,
last-reviewed metadata, and per-student preparation checklists.
"""

from flask import Blueprint, jsonify, render_template, request, session as flask_session

from utils.public_sector_routes import (
    PublicSectorRoutesError,
    get_student_public_sector_state,
    toggle_public_sector_checklist_item,
)

public_sector_routes_bp = Blueprint("public_sector_routes", __name__)


def _resolve_student_id() -> str | None:
    uid = flask_session.get("user_id") or flask_session.get("student_id")
    return str(uid).strip() if uid else None


@public_sector_routes_bp.route("/public-sector-routes", methods=["GET"])
def public_sector_routes_page():
    """Render the PSU (GATE), SSC, and Bank exam routes overview & checklists."""
    student_id = _resolve_student_id()
    guide = get_student_public_sector_state(
        student_id=student_id,
        session_store=flask_session,
    )
    return render_template("public_sector_routes.html", guide=guide)


@public_sector_routes_bp.route("/api/public-sector-routes", methods=["GET"])
def api_get_public_sector_routes():
    """Return curated PSU, SSC, and Bank exam route data and checklist progress."""
    student_id = _resolve_student_id()
    guide = get_student_public_sector_state(
        student_id=student_id,
        session_store=flask_session,
    )
    return jsonify({"success": True, **guide}), 200


@public_sector_routes_bp.route("/api/public-sector-routes/checklist", methods=["POST"])
def api_toggle_public_sector_checklist():
    """Toggle or set a preparation checklist item for the active student/session."""
    payload = request.get_json(silent=True) or {}
    item_id = (payload.get("item_id") or "").strip()
    if not item_id:
        return jsonify({"success": False, "error": "item_id is required."}), 400

    completed = payload.get("completed")
    if completed is not None:
        completed = bool(completed)

    student_id = _resolve_student_id()
    try:
        result = toggle_public_sector_checklist_item(
            item_id=item_id,
            completed=completed,
            student_id=student_id,
            session_store=flask_session,
        )
        return jsonify({"success": True, **result}), 200
    except PublicSectorRoutesError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code
