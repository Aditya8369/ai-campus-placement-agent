import uuid
from flask import Blueprint, jsonify, render_template, request, session

from utils.flashcard_engine import (
    FlashcardEngineError,
    get_flashcard_deck,
    record_flashcard_review,
    reset_flashcard_progress,
)

cs_flashcards_bp = Blueprint("cs_flashcards", __name__)


def _resolve_flashcard_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@cs_flashcards_bp.route("/cs-flashcards", methods=["GET"])
def cs_flashcards_page():
    user_id = _resolve_flashcard_user_id()
    subject = (request.args.get("subject") or "ALL").strip().upper()
    deck = get_flashcard_deck(user_id=user_id, subject_filter=subject)
    return render_template("cs_flashcards.html", deck=deck)


@cs_flashcards_bp.route("/api/flashcards", methods=["GET"])
def api_get_flashcard_deck():
    user_id = _resolve_flashcard_user_id()
    subject = (request.args.get("subject") or "ALL").strip().upper()
    needs_review_only = str(request.args.get("needs_review", "false")).lower() in ("true", "1")
    try:
        deck = get_flashcard_deck(
            user_id=user_id,
            subject_filter=subject,
            only_needs_review=needs_review_only,
        )
        return jsonify({"success": True, **deck}), 200
    except FlashcardEngineError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@cs_flashcards_bp.route("/api/flashcards/review", methods=["POST"])
def api_review_flashcard():
    user_id = _resolve_flashcard_user_id()
    payload = request.get_json(silent=True) or {}
    card_id = payload.get("card_id", "")
    rating = payload.get("rating", "")
    subject_filter = (payload.get("subject_filter") or "ALL").strip().upper()

    try:
        card_state = record_flashcard_review(
            user_id=user_id,
            card_id=card_id,
            rating=rating,
        )
        deck = get_flashcard_deck(user_id=user_id, subject_filter=subject_filter)
        return (
            jsonify(
                {
                    "success": True,
                    "card_state": card_state,
                    "summary": deck["summary"],
                }
            ),
            200,
        )
    except FlashcardEngineError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@cs_flashcards_bp.route("/api/flashcards/reset", methods=["POST"])
def api_reset_flashcards():
    user_id = _resolve_flashcard_user_id()
    payload = request.get_json(silent=True) or {}
    subject_filter = (payload.get("subject_filter") or "ALL").strip().upper()

    try:
        cleared = reset_flashcard_progress(user_id=user_id, subject_filter=subject_filter)
        deck = get_flashcard_deck(user_id=user_id, subject_filter=subject_filter)
        return jsonify({"success": True, "cleared_count": cleared, **deck}), 200
    except FlashcardEngineError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
