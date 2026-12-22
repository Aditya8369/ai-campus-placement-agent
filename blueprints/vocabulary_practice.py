"""
Vocabulary Practice Blueprint (#2374)
===================================
Serves curated verbal-ability & interview vocabulary lists, short daily quiz
adapted with spaced-repetition scheduling, and per-student streak/progress tracking.
"""

from __future__ import annotations

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from utils.vocab_practice_service import (
    get_daily_vocab_quiz,
    get_vocab_catalog,
    record_vocab_quiz_answer,
)

vocabulary_practice_bp = Blueprint("vocabulary_practice", __name__)


def _resolve_student_id() -> str:
    uid = (
        flask_session.get("user_id")
        or getattr(g, "user_id", None)
        or flask_session.get("student_id")
    )
    if uid and str(uid).strip():
        return str(uid).strip()
    return "default_student"


@vocabulary_practice_bp.route("/vocabulary", methods=["GET"])
def vocabulary_page():
    """Render Vocabulary Word Explorer & Daily Spaced-Repetition Quiz."""
    student_id = _resolve_student_id()
    selected_category = (request.args.get("category") or "all").strip().lower()
    search_q = (request.args.get("q") or "").strip()

    try:
        catalog = get_vocab_catalog(
            student_id=student_id,
            category=selected_category,
            search=search_q,
        )
    except ValueError:
        selected_category = "all"
        catalog = get_vocab_catalog(student_id=student_id, search=search_q)

    quiz = get_daily_vocab_quiz(student_id=student_id, category=selected_category, count=8)
    return render_template(
        "vocabulary_practice.html",
        catalog=catalog,
        quiz=quiz,
        selected_category=selected_category,
        search_q=search_q,
    )


@vocabulary_practice_bp.route("/api/vocabulary/words", methods=["GET"])
def api_vocabulary_words():
    """List curated words filtered by category or search query."""
    student_id = _resolve_student_id()
    category = request.args.get("category")
    search_q = request.args.get("q")
    try:
        catalog = get_vocab_catalog(student_id=student_id, category=category, search=search_q)
        return jsonify({"success": True, **catalog}), 200
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@vocabulary_practice_bp.route("/api/vocabulary/daily-quiz", methods=["GET"])
def api_vocabulary_daily_quiz():
    """Return adaptive spaced-repetition daily quiz for the active student."""
    student_id = _resolve_student_id()
    category = request.args.get("category") or "all"
    try:
        count = int(request.args.get("count") or 8)
    except (TypeError, ValueError):
        count = 8

    try:
        quiz = get_daily_vocab_quiz(student_id=student_id, category=category, count=count)
        return jsonify({"success": True, **quiz}), 200
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@vocabulary_practice_bp.route("/api/vocabulary/quiz/answer", methods=["POST"])
def api_vocabulary_quiz_answer():
    """Score a quiz answer offline and update student SRS schedule & streak."""
    student_id = _resolve_student_id()
    payload = request.get_json(silent=True) or {}
    word_id = payload.get("word_id") or ""
    selected_meaning = payload.get("selected_meaning")
    selected_index = payload.get("selected_index")
    choices = payload.get("choices") if isinstance(payload.get("choices"), list) else None

    try:
        result = record_vocab_quiz_answer(
            student_id=student_id,
            word_id=word_id,
            selected_meaning=selected_meaning,
            selected_index=selected_index,
            choices=choices,
        )
        return jsonify({"success": True, **result}), 200
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
