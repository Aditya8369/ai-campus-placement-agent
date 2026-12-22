"""
Quantified Resume Bullet Wizard Blueprint (#2384)
================================================
Asks five short metric questions (scale, users, time saved, accuracy, team size),
generates two deterministic bullet options omitting unknown values and flagging
guesses without calling AI, and lets students edit and copy the final bullet.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request

from utils.bullet_quantifier_service import (
    METRIC_QUESTIONS,
    BulletQuantifierError,
    generate_quantified_bullets,
)

bullet_quantifier_bp = Blueprint("bullet_quantifier", __name__)


@bullet_quantifier_bp.route("/bullet-quantifier", methods=["GET"])
def bullet_quantifier_page():
    """Render the interactive 5-question quantified bullet builder."""
    return render_template("bullet_quantifier.html", questions=METRIC_QUESTIONS)


@bullet_quantifier_bp.route("/api/bullet-quantifier/questions", methods=["GET"])
def api_bullet_quantifier_questions():
    """Return the five guided metric questions."""
    return jsonify({"success": True, "questions": METRIC_QUESTIONS}), 200


@bullet_quantifier_bp.route("/api/bullet-quantifier/generate", methods=["POST"])
def api_generate_quantified_bullets():
    """Generate two quantified bullet options deterministically without inventing numbers."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    try:
        result = generate_quantified_bullets(payload)
    except BulletQuantifierError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    return jsonify({"success": True, **result}), 200
