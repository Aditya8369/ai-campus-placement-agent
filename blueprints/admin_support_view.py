"""
Admin Read-Only Student Support View Blueprint (#2381)
======================================================
Allows authenticated administrators to open a read-only view of a student's
dashboard after recording a required reason in the audit log, displays a
session banner across pages, blocks all write actions, and allows ending the
session cleanly.
"""

from __future__ import annotations

from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session as flask_session,
    url_for,
)

from utils.admin_support_view_service import (
    SupportViewError,
    end_support_session,
    get_active_support_view,
    get_support_view_audit_logs,
    start_support_session,
)
from utils.database import get_student_versions

admin_support_view_bp = Blueprint("admin_support_view", __name__)


def _check_admin_authorized() -> bool:
    from routes.admin import _is_admin_request_authorized

    return _is_admin_request_authorized()


def _resolve_admin_actor_id() -> str:
    uid = (
        flask_session.get("admin_id")
        or (flask_session.get("user", {}).get("id") if isinstance(flask_session.get("user"), dict) else None)
        or flask_session.get("user_id")
        or flask_session.get("user_email")
    )
    if uid and str(uid).strip():
        return str(uid).strip()
    if request.headers.get("X-Admin-Key") or request.args.get("admin_key"):
        return "admin_api_key"
    return "admin"


def _resolve_student_landing_url(student_id: str) -> str:
    """Finds the student's latest dashboard URL, falling back to `/history`."""
    try:
        versions = get_student_versions(student_id)
        if versions and isinstance(versions[0], dict) and versions[0].get("id"):
            return url_for("dashboard", analysis_id=versions[0]["id"])
    except Exception:
        pass
    return "/history"


@admin_support_view_bp.route("/admin/support-view", methods=["GET"])
def admin_support_view_console():
    """Admin-only launchpad and audit log viewer for read-only support sessions."""
    if not _check_admin_authorized():
        return jsonify({"success": False, "error": "Unauthorized: Administrator access required."}), 403

    student_prefill = (request.args.get("student_id") or "").strip()
    logs = get_support_view_audit_logs(
        student_id=student_prefill or None,
        limit=50,
    )
    active_session = get_active_support_view(flask_session)
    return render_template(
        "admin_support_view.html",
        student_prefill=student_prefill,
        audit_logs=logs,
        active_session=active_session,
    )


@admin_support_view_bp.route("/admin/support-view/start", methods=["POST"])
@admin_support_view_bp.route("/api/admin/support-view/start", methods=["POST"])
def api_start_support_view():
    """Start an audited read-only support view session for a student dashboard (Admin only)."""
    if not _check_admin_authorized():
        return jsonify({"success": False, "error": "Unauthorized: Administrator access required."}), 403

    payload = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    if not isinstance(payload, dict):
        payload = {}

    admin_id = _resolve_admin_actor_id()
    student_id = str(payload.get("student_id") or "")
    reason = str(payload.get("reason") or "")
    is_json_req = request.is_json or request.path.startswith("/api/")

    try:
        state = start_support_session(
            admin_id=admin_id,
            student_id=student_id,
            reason=reason,
            session_store=flask_session,
        )
    except SupportViewError as exc:
        if is_json_req:
            return jsonify({"success": False, "message": exc.message}), exc.status_code
        flash(exc.message, "danger")
        return redirect(url_for("admin_support_view.admin_support_view_console"))

    redirect_url = _resolve_student_landing_url(state["student_id"])
    if is_json_req:
        return jsonify(
            {
                "success": True,
                "support_session": state,
                "redirect_url": redirect_url,
            }
        ), 200

    return redirect(redirect_url)


@admin_support_view_bp.route("/admin/support-view/end", methods=["POST"])
@admin_support_view_bp.route("/api/admin/support-view/end", methods=["POST"])
def api_end_support_view():
    """End the active read-only support view session and restore admin state."""
    result = end_support_session(session_store=flask_session)
    if request.is_json or request.path.startswith("/api/"):
        return jsonify({"success": True, **(result or {"ended": False})}), 200
    flash("Read-only support session ended.", "info")
    return redirect(url_for("admin_support_view.admin_support_view_console"))


@admin_support_view_bp.route("/api/admin/support-view/audit-logs", methods=["GET"])
def api_list_support_view_audit_logs():
    """Return recorded admin support view sessions with admin, student, reason, and timestamps."""
    if not _check_admin_authorized():
        return jsonify({"success": False, "error": "Unauthorized: Administrator access required."}), 403

    student_id = (request.args.get("student_id") or "").strip() or None
    limit = request.args.get("limit", 50, type=int)
    logs = get_support_view_audit_logs(student_id=student_id, limit=limit)
    return jsonify({"success": True, "count": len(logs), "audit_logs": logs}), 200
