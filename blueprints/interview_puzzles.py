"""
Interview Logical Puzzles Blueprint (#1950)
===========================================
Serves 28+ curated interview logical puzzles with difficulty filters,
progressive hints, worked solutions hidden until revealed, and per-student
solved-status tracking.
"""

from flask import Blueprint, jsonify, render_template, request, session as flask_session

from utils.interview_puzzles import (
    InterviewPuzzlesError,
    get_progressive_hint,
    get_puzzles_for_student,
    reveal_puzzle_solution,
    set_puzzle_solved_status,
)

interview_puzzles_bp = Blueprint("interview_puzzles", __name__)


def _resolve_student_id() -> str | None:
    uid = flask_session.get("user_id") or flask_session.get("student_id")
    return str(uid).strip() if uid else None


@interview_puzzles_bp.route("/interview-puzzles", methods=["GET"])
def interview_puzzles_page():
    """Render the interview puzzles practice page (solutions hidden by default)."""
    difficulty = (request.args.get("difficulty") or "").strip()
    category = (request.args.get("category") or "").strip()
    student_id = _resolve_student_id()
    state = get_puzzles_for_student(
        difficulty=difficulty,
        category=category,
        student_id=student_id,
        session_store=flask_session,
    )
    return render_template(
        "interview_puzzles.html",
        state=state,
        active_difficulty=difficulty or "all",
        active_category=category or "all",
    )


@interview_puzzles_bp.route("/api/interview-puzzles", methods=["GET"])
def api_list_interview_puzzles():
    """Return puzzles (without worked solutions) and student solved progress."""
    difficulty = (request.args.get("difficulty") or "").strip()
    category = (request.args.get("category") or "").strip()
    student_id = _resolve_student_id()
    state = get_puzzles_for_student(
        difficulty=difficulty,
        category=category,
        student_id=student_id,
        session_store=flask_session,
    )
    return jsonify({"success": True, **state}), 200


@interview_puzzles_bp.route("/api/interview-puzzles/<puzzle_id>/hint", methods=["POST"])
def api_get_puzzle_hint(puzzle_id: str):
    """Reveal the next progressive hint for a puzzle without leaking the solution."""
    payload = request.get_json(silent=True) or {}
    hint_index = payload.get("hint_index")
    student_id = _resolve_student_id()
    try:
        data = get_progressive_hint(
            puzzle_id=puzzle_id,
            hint_index=hint_index,
            student_id=student_id,
            session_store=flask_session,
        )
        return jsonify({"success": True, **data}), 200
    except InterviewPuzzlesError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code


@interview_puzzles_bp.route("/api/interview-puzzles/<puzzle_id>/reveal", methods=["POST"])
def api_reveal_puzzle_solution(puzzle_id: str):
    """Record the student's attempt and reveal the worked solution on request."""
    payload = request.get_json(silent=True) or {}
    attempt_text = str(payload.get("attempt") or "")
    reveal = payload.get("reveal", True)
    student_id = _resolve_student_id()
    try:
        data = reveal_puzzle_solution(
            puzzle_id=puzzle_id,
            attempt_text=attempt_text,
            reveal=bool(reveal),
            student_id=student_id,
            session_store=flask_session,
        )
        return jsonify({"success": True, **data}), 200
    except InterviewPuzzlesError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code


@interview_puzzles_bp.route("/api/interview-puzzles/<puzzle_id>/solved", methods=["POST"])
def api_set_puzzle_solved(puzzle_id: str):
    """Persist whether the active student has solved this puzzle."""
    payload = request.get_json(silent=True) or {}
    solved = bool(payload.get("solved", True))
    student_id = _resolve_student_id()
    try:
        data = set_puzzle_solved_status(
            puzzle_id=puzzle_id,
            solved=solved,
            student_id=student_id,
            session_store=flask_session,
        )
        return jsonify({"success": True, **data}), 200
    except InterviewPuzzlesError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code
