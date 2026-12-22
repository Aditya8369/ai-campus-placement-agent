"""
Post-Offer Safety & Revocation Prevention Blueprint (#2380)
===========================================================
Serves the Do/Don't post-offer safety guide (documents, communication, social
media, competing offers, notice periods), typical BGV reminders, joining-date
adaptive timeline, and persistent checklist without altering existing offer tools.
"""

from __future__ import annotations

from typing import Optional

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from utils.offer_safety_service import (
    OfferSafetyError,
    get_offer_safety_state,
    save_offer_safety_progress,
)

offer_safety_bp = Blueprint("offer_safety", __name__)


def _resolve_student_id() -> Optional[str]:
    uid = (
        flask_session.get("user_id")
        or getattr(g, "user_id", None)
        or flask_session.get("student_id")
    )
    if uid and str(uid).strip():
        return str(uid).strip()
    return None


@offer_safety_bp.route("/offer-safety", methods=["GET"])
def offer_safety_page():
    """Render the Post-Offer Safety Do/Don't Guide, BGV reminders, and adaptive checklist."""
    student_id = _resolve_student_id()
    state = get_offer_safety_state(student_id=student_id, session_store=flask_session)
    return render_template("offer_safety.html", state=state)


@offer_safety_bp.route("/api/offer-safety/state", methods=["GET"])
def api_get_offer_safety_state():
    """Return curated Do/Don't guide, BGV reminders, and persisted checklist state."""
    student_id = _resolve_student_id()
    state = get_offer_safety_state(student_id=student_id, session_store=flask_session)
    return jsonify({"success": True, **state}), 200


@offer_safety_bp.route("/api/offer-safety/progress", methods=["POST"])
def api_save_offer_safety_progress():
    """Save ticked checklist items and/or joining date, returning adapted target dates."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"success": False, "message": "JSON object payload is required."}), 400

    student_id = _resolve_student_id()
    checked_ids = payload.get("checked_ids") if "checked_ids" in payload else None
    joining_date = payload.get("joining_date") if "joining_date" in payload else None

    try:
        state = save_offer_safety_progress(
            checked_ids=checked_ids,
            joining_date=joining_date,
            student_id=student_id,
            session_store=flask_session,
        )
    except OfferSafetyError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    return jsonify({"success": True, **state}), 200
