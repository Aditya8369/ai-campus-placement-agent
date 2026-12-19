"""
Code Review Practice Blueprint (#2226)
=====================================
Serves accessible Python & Java code diffs with planted bug, security, style,
and performance issues; scores student-submitted issues with partial credit; and
reveals explanations only after submission.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request

from utils.code_review_service import (
    VALID_CATEGORIES,
    VALID_DIFFICULTIES,
    VALID_LANGUAGES,
    CodeReviewPracticeError,
    list_diffs_for_student,
    score_code_review_submission,
)

code_review_bp = Blueprint("code_review_practice", __name__)


@code_review_bp.route("/coding-practice/code-review", methods=["GET"])
def code_review_practice_page():
    """Render the accessible Code Review practice workspace."""
    language = (request.args.get("language") or "all").strip().lower()
    difficulty = (request.args.get("difficulty") or "all").strip().lower()
    category = (request.args.get("category") or "all").strip().lower()
    diffs = list_diffs_for_student(
        language=language,
        difficulty=difficulty,
        category=category,
    )
    return render_template(
        "code_review_practice.html",
        diffs=diffs,
        languages=VALID_LANGUAGES,
        difficulties=VALID_DIFFICULTIES,
        categories=VALID_CATEGORIES,
        selected_language=language,
        selected_difficulty=difficulty,
        selected_category=category,
    )


@code_review_bp.route("/api/coding-practice/code-review/diffs", methods=["GET"])
def api_list_code_review_diffs():
    """Return filtered code review diffs with planted explanations hidden."""
    language = (request.args.get("language") or "all").strip().lower()
    difficulty = (request.args.get("difficulty") or "all").strip().lower()
    category = (request.args.get("category") or "all").strip().lower()
    diffs = list_diffs_for_student(
        language=language,
        difficulty=difficulty,
        category=category,
    )
    return jsonify({"success": True, "diffs": diffs, "count": len(diffs)}), 200


@code_review_bp.route("/api/coding-practice/code-review/submit", methods=["POST"])
def api_submit_code_review():
    """Score student-identified review issues with partial credit and reveal explanations."""
    payload = request.get_json(silent=True) or {}
    diff_id = payload.get("diff_id", "")
    submitted_issues = payload.get("issues")
    if submitted_issues is None:
        submitted_issues = payload.get("issues_text", "")

    try:
        result = score_code_review_submission(diff_id=diff_id, submitted_issues=submitted_issues)
    except CodeReviewPracticeError as exc:
        return jsonify({"success": False, "error": str(exc)}), exc.status_code

    return jsonify({"success": True, "result": result}), 200
