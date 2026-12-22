"""
Opt-In SMS Deadline & Interview Reminders Blueprint (#2383)
=========================================================
Exposes student-facing SMS enrollment with one-time code verification,
timing customization, immediate unsubscribe (plus inbound `STOP` webhook),
and clean feature gating when no SMS provider is configured.
"""

from __future__ import annotations

import uuid

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from utils.sms_reminder_service import (
    DEFAULT_LEAD_HOURS,
    SmsReminderError,
    get_sms_preferences,
    handle_inbound_sms_stop,
    start_sms_verification,
    unsubscribe_sms,
    update_sms_timing_preferences,
    verify_sms_otp,
)

sms_reminders_bp = Blueprint("sms_reminders", __name__)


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


def _parse_bool(val: object, *, default: bool = True) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("true", "1", "yes", "on")


@sms_reminders_bp.route("/sms-reminders", methods=["GET"])
def sms_reminders_page():
    """Render opt-in SMS reminders verification, timing, and unsubscribe settings."""
    student_id = _resolve_student_id()
    state = get_sms_preferences(student_id)
    return render_template("sms_reminders.html", state=state)


@sms_reminders_bp.route("/api/sms-reminders/status", methods=["GET"])
def api_sms_reminders_status():
    """Return non-sensitive SMS opt-in status and provider availability."""
    student_id = _resolve_student_id()
    state = get_sms_preferences(student_id)
    return jsonify({"success": True, "state": state}), 200


@sms_reminders_bp.route("/api/sms-reminders/send-otp", methods=["POST"])
def api_sms_send_otp():
    """Send a 6-digit one-time verification code to the encrypted phone number."""
    student_id = _resolve_student_id()
    payload = request.get_json(silent=True) or {}

    try:
        state = start_sms_verification(
            student_id=student_id,
            phone_number=str(payload.get("phone_number") or ""),
            lead_hours=payload.get("lead_hours", DEFAULT_LEAD_HOURS),
            deadline_reminders=_parse_bool(payload.get("deadline_reminders"), default=True),
            interview_reminders=_parse_bool(payload.get("interview_reminders"), default=True),
        )
        return jsonify({"success": True, "state": state}), 200
    except SmsReminderError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@sms_reminders_bp.route("/api/sms-reminders/verify-otp", methods=["POST"])
def api_sms_verify_otp():
    """Confirm the 6-digit verification code and activate SMS reminders."""
    student_id = _resolve_student_id()
    payload = request.get_json(silent=True) or {}

    try:
        state = verify_sms_otp(
            student_id=student_id,
            code=str(payload.get("code") or ""),
        )
        return jsonify({"success": True, "state": state}), 200
    except SmsReminderError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@sms_reminders_bp.route("/api/sms-reminders/preferences", methods=["POST"])
def api_sms_update_preferences():
    """Update reminder lead timing and reminder channels for a verified student."""
    student_id = _resolve_student_id()
    payload = request.get_json(silent=True) or {}

    try:
        state = update_sms_timing_preferences(
            student_id=student_id,
            lead_hours=payload.get("lead_hours", DEFAULT_LEAD_HOURS),
            deadline_reminders=(
                _parse_bool(payload["deadline_reminders"])
                if "deadline_reminders" in payload
                else None
            ),
            interview_reminders=(
                _parse_bool(payload["interview_reminders"])
                if "interview_reminders" in payload
                else None
            ),
        )
        return jsonify({"success": True, "state": state}), 200
    except SmsReminderError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@sms_reminders_bp.route("/api/sms-reminders/unsubscribe", methods=["POST"])
def api_sms_unsubscribe():
    """Immediately unsubscribe the student from all SMS reminders."""
    student_id = _resolve_student_id()
    state = unsubscribe_sms(student_id=student_id)
    return jsonify({"success": True, "unsubscribed": True, "state": state}), 200


@sms_reminders_bp.route("/api/sms-reminders/webhook/stop", methods=["POST"])
def api_sms_inbound_stop_webhook():
    """Process inbound SMS `STOP` keyword webhook to opt out immediately."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    from_phone = str(payload.get("From") or payload.get("from_phone") or "")
    body = str(payload.get("Body") or payload.get("body") or "")

    try:
        stopped = handle_inbound_sms_stop(from_phone=from_phone, body=body)
        return jsonify({"success": True, "stopped": stopped}), 200
    except SmsReminderError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
