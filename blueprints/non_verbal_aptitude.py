"""
Non-Verbal Reasoning Aptitude Blueprint (#2370)
===============================================
Provides timed inline-SVG practice across Figure Series, Odd-One-Out, and
Mirror Images with difficulty/subtype filtering and immediate pattern
explanations after each answer, without altering existing aptitude routes.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request

from utils.non_verbal_aptitude_service import (
    check_non_verbal_answer,
    filter_non_verbal_questions,
    get_non_verbal_catalog,
)

non_verbal_aptitude_bp = Blueprint("non_verbal_aptitude", __name__)


@non_verbal_aptitude_bp.route("/aptitude/non-verbal", methods=["GET"])
def non_verbal_aptitude_page():
    """Render Timed Non-Verbal Reasoning Practice (Figure Series, Odd-One-Out, Mirror Images)."""
    selected_subtype = (request.args.get("subtype") or "all").strip().lower()
    selected_difficulty = (request.args.get("difficulty") or "all").strip().lower()
    catalog = get_non_verbal_catalog()

    try:
        questions = filter_non_verbal_questions(
            subtype=selected_subtype,
            difficulty=selected_difficulty,
            include_answers=True,
        )
    except ValueError:
        selected_subtype = "all"
        selected_difficulty = "all"
        questions = filter_non_verbal_questions(include_answers=True)

    return render_template(
        "non_verbal_aptitude.html",
        catalog=catalog,
        questions=questions,
        selected_subtype=selected_subtype,
        selected_difficulty=selected_difficulty,
    )


@non_verbal_aptitude_bp.route("/api/aptitude/non-verbal/questions", methods=["GET"])
def api_non_verbal_questions():
    """Filter inline-SVG questions by subtype and difficulty."""
    subtype = request.args.get("subtype")
    difficulty = request.args.get("difficulty")
    include_answers = (request.args.get("include_answers") or "true").lower() != "false"
    try:
        questions = filter_non_verbal_questions(
            subtype=subtype,
            difficulty=difficulty,
            include_answers=include_answers,
        )
        return jsonify({"success": True, "count": len(questions), "questions": questions}), 200
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@non_verbal_aptitude_bp.route("/api/aptitude/non-verbal/check", methods=["POST"])
def api_check_non_verbal_answer():
    """Check one submitted answer and return the pattern explanation immediately."""
    payload = request.get_json(silent=True) or {}
    qid = payload.get("question_id") or ""
    selected_idx = payload.get("selected_index")
    try:
        res = check_non_verbal_answer(qid, selected_idx)
        return jsonify({"success": True, **res}), 200
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
