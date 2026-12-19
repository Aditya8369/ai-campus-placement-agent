"""
5-Minute Phone Screening Simulator Blueprint (#2229)
====================================================
Serves the 5-minute recruiter phone-screen simulator (6-8 short questions on
availability, notice, location, and expectations), quiet-call checklist with
persistent progress, and clarity/brevity/professionalism evaluation for text and
voice responses.
"""

from __future__ import annotations

from typing import Optional

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from utils.phone_screening_service import (
    PhoneScreeningError,
    evaluate_full_screening,
    evaluate_screening_answer,
    get_screening_progress,
    save_checklist_progress,
    save_screening_session_result,
)

phone_screening_bp = Blueprint("phone_screening", __name__)


def _resolve_student_id() -> Optional[str]:
    uid = flask_session.get("user_id") or getattr(g, "user_id", None) or flask_session.get("student_id")
    if uid and str(uid).strip():
        return str(uid).strip()
    return None


@phone_screening_bp.route("/phone-screening", methods=["GET"])
def phone_screening_page():
    """Render the 5-minute phone screening simulator and quiet-call checklist."""
    student_id = _resolve_student_id()
    state = get_screening_progress(student_id=student_id, session_store=flask_session)
    return render_template("phone_screening.html", state=state)


@phone_screening_bp.route("/api/phone-screening/state", methods=["GET"])
def api_phone_screening_state():
    """Return questions, persisted quiet-call checklist progress, and last run summary."""
    student_id = _resolve_student_id()
    state = get_screening_progress(student_id=student_id, session_store=flask_session)
    return jsonify({"success": True, **state}), 200


@phone_screening_bp.route("/api/phone-screening/checklist", methods=["POST"])
def api_save_phone_screening_checklist():
    """Persist ticked quiet-call checklist item IDs across requests."""
    payload = request.get_json(silent=True) or {}
    checked_ids = payload.get("checked_ids")
    if not isinstance(checked_ids, list):
        return jsonify({"success": False, "error": "checked_ids must be a list."}), 400

    student_id = _resolve_student_id()
    state = save_checklist_progress(
        checked_ids,
        student_id=student_id,
        session_store=flask_session,
    )
    return jsonify({"success": True, **state}), 200


@phone_screening_bp.route("/api/phone-screening/evaluate-answer", methods=["POST"])
def api_evaluate_screening_answer():
    """Evaluate a single screening response on clarity, brevity, and professionalism."""
    payload = request.get_json(silent=True) or {}
    question_id = payload.get("question_id", "")
    answer_text = payload.get("answer_text", "")
    mode = payload.get("mode", "text")
    raw_duration = payload.get("duration_seconds")
    duration = int(raw_duration) if raw_duration is not None and str(raw_duration).strip() != "" else None

    try:
        evaluation = evaluate_screening_answer(
            question_id=question_id,
            answer_text=answer_text,
            duration_seconds=duration,
            mode=mode,
        )
    except PhoneScreeningError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400

    return jsonify({"success": True, "evaluation": evaluation}), 200


@phone_screening_bp.route("/api/phone-screening/complete", methods=["POST"])
def api_complete_phone_screening():
    """Evaluate a full screening simulation run and persist the latest summary."""
    payload = request.get_json(silent=True) or {}
    answers = payload.get("answers") or []
    try:
        elapsed = int(payload.get("total_elapsed_seconds") or 0)
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "total_elapsed_seconds must be an integer."}), 400

    try:
        report = evaluate_full_screening(answers=answers, total_elapsed_seconds=elapsed)
    except PhoneScreeningError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400

    student_id = _resolve_student_id()
    save_screening_session_result(report, student_id=student_id, session_store=flask_session)
    return jsonify({"success": True, "report": report}), 200
