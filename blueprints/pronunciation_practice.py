"""
Pronunciation & Self-Intro Audio Practice Blueprint (#1952)
===========================================================
Serves curated mispronounced technical terms and student-added names/terms.
All text-to-speech playback and voice recording happen strictly in the browser;
no audio files are uploaded or stored on the server.
"""

from flask import Blueprint, jsonify, render_template, request, session as flask_session

from utils.pronunciation_practice import (
    PronunciationPracticeError,
    add_custom_pronunciation_term,
    delete_custom_pronunciation_term,
    get_pronunciation_practice_state,
)

pronunciation_practice_bp = Blueprint("pronunciation_practice", __name__)


def _resolve_student_id() -> str | None:
    uid = flask_session.get("user_id") or flask_session.get("student_id")
    return str(uid).strip() if uid else None


@pronunciation_practice_bp.route("/pronunciation-practice", methods=["GET"])
def pronunciation_practice_page():
    """Render the browser-only pronunciation & self-intro audio practice page."""
    student_id = _resolve_student_id()
    state = get_pronunciation_practice_state(
        student_id=student_id,
        session_store=flask_session,
    )
    return render_template("pronunciation_practice.html", state=state)


@pronunciation_practice_bp.route("/api/pronunciation-practice", methods=["GET"])
def api_get_pronunciation_practice():
    """Return curated terms, sample self-intro lines, and custom names/terms."""
    student_id = _resolve_student_id()
    state = get_pronunciation_practice_state(
        student_id=student_id,
        session_store=flask_session,
    )
    return jsonify({"success": True, **state}), 200


@pronunciation_practice_bp.route("/api/pronunciation-practice/terms", methods=["POST"])
def api_add_custom_pronunciation_term():
    """Add a student's own name or custom technical term (text only, no audio)."""
    payload = request.get_json(silent=True) or {}
    student_id = _resolve_student_id()
    try:
        res = add_custom_pronunciation_term(
            term=payload.get("term", ""),
            phonetic=payload.get("phonetic", ""),
            spoken_text=payload.get("spoken_text", ""),
            category=payload.get("category", "My Name & Terms"),
            common_mistake=payload.get("common_mistake", ""),
            student_id=student_id,
            session_store=flask_session,
        )
        return jsonify({"success": True, **res}), 201
    except PronunciationPracticeError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code


@pronunciation_practice_bp.route("/api/pronunciation-practice/terms/<term_id>", methods=["DELETE"])
def api_delete_custom_pronunciation_term(term_id: str):
    """Delete a custom name or term created by the active student/session."""
    student_id = _resolve_student_id()
    deleted = delete_custom_pronunciation_term(
        term_id=term_id,
        student_id=student_id,
        session_store=flask_session,
    )
    if not deleted:
        return jsonify({"success": False, "error": "Custom term not found."}), 404
    return jsonify({"success": True, "deleted_id": term_id}), 200
