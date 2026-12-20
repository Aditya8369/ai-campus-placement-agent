"""
Private Email Forwarding & Confirmed Application Drafts Blueprint (#2379)
=======================================================================
Provides per-student private forwarding addresses, sender allowlist controls,
inbound email parsing that discards raw bodies and ignores unknown senders and
attachments safely, and explicit student confirmation before saving to tracker.
"""

from __future__ import annotations

import uuid

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from routes.common import APPLICATION_STAGES
from utils.tracker_email_forwarding_service import (
    EmailForwardingError,
    add_allowed_forwarding_sender,
    confirm_tracker_draft,
    discard_tracker_draft,
    get_or_create_forwarding_profile,
    ingest_forwarded_email,
    list_tracker_drafts,
)

tracker_forwarding_bp = Blueprint("tracker_forwarding", __name__)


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


@tracker_forwarding_bp.route("/tracker/forwarding", methods=["GET"])
def tracker_forwarding_page():
    """Render private forwarding address settings and pending application drafts."""
    student_id = _resolve_student_id()
    session_email = flask_session.get("user_email") or None
    profile = get_or_create_forwarding_profile(
        student_id=student_id,
        allowed_sender_email=session_email,
    )
    drafts = list_tracker_drafts(student_id=student_id, status_filter="pending")
    return render_template(
        "tracker_forwarding.html",
        profile=profile,
        drafts=drafts,
        stages=APPLICATION_STAGES,
    )


@tracker_forwarding_bp.route("/api/tracker/forwarding/profile", methods=["GET"])
def api_get_forwarding_profile():
    """Return the student's private forwarding address and authorized sender list."""
    student_id = _resolve_student_id()
    session_email = flask_session.get("user_email") or None
    profile = get_or_create_forwarding_profile(
        student_id=student_id,
        allowed_sender_email=session_email,
    )
    return jsonify({"success": True, "profile": profile}), 200


@tracker_forwarding_bp.route("/api/tracker/forwarding/sender", methods=["POST"])
def api_update_forwarding_sender():
    """Register an authorized sender email or rotate the private forwarding token."""
    student_id = _resolve_student_id()
    payload = request.get_json(silent=True) or {}

    try:
        if payload.get("rotate"):
            profile = get_or_create_forwarding_profile(
                student_id=student_id,
                rotate=True,
            )
        else:
            profile = add_allowed_forwarding_sender(
                student_id=student_id,
                sender_email=str(payload.get("sender_email") or ""),
            )
    except EmailForwardingError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    return jsonify({"success": True, "profile": profile}), 200


@tracker_forwarding_bp.route("/api/tracker/forwarding/inbound", methods=["POST"])
def api_ingest_forwarded_email():
    """
    Inbound forwarding webhook: ignores unknown senders & attachments safely,
    parses company/role/date into a pending draft, and discards email body.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    result = ingest_forwarded_email(
        to_address=str(payload.get("to") or payload.get("to_address") or ""),
        from_address=str(payload.get("from") or payload.get("from_address") or ""),
        subject=str(payload.get("subject") or ""),
        body=str(payload.get("body") or payload.get("text") or ""),
        attachments=payload.get("attachments") if isinstance(payload.get("attachments"), list) else None,
    )
    return jsonify({"success": True, **result}), 200


@tracker_forwarding_bp.route("/api/tracker/forwarding/drafts", methods=["GET"])
def api_list_tracker_drafts():
    """List pending email-parsed tracker drafts awaiting student confirmation."""
    student_id = _resolve_student_id()
    drafts = list_tracker_drafts(student_id=student_id, status_filter="pending")
    return jsonify({"success": True, "count": len(drafts), "drafts": drafts}), 200


@tracker_forwarding_bp.route("/api/tracker/forwarding/drafts/<draft_id>/confirm", methods=["POST"])
def api_confirm_tracker_draft(draft_id: str):
    """Confirm and save a parsed draft entry into the job application tracker."""
    student_id = _resolve_student_id()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    try:
        res = confirm_tracker_draft(
            student_id=student_id,
            draft_id=draft_id,
            overrides=payload,
        )
    except EmailForwardingError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    return jsonify({"success": True, **res}), 200


@tracker_forwarding_bp.route("/api/tracker/forwarding/drafts/<draft_id>", methods=["DELETE"])
def api_discard_tracker_draft(draft_id: str):
    """Discard a pending draft without saving to the tracker."""
    student_id = _resolve_student_id()
    discarded = discard_tracker_draft(student_id=student_id, draft_id=draft_id)
    if not discarded:
        return jsonify({"success": False, "message": "Draft not found."}), 404
    return jsonify({"success": True, "discarded": True}), 200
