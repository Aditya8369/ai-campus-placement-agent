from flask import Blueprint, jsonify, render_template, request

from utils.aptitude_drill_engine import (
    AptitudeDrillError,
    get_aptitude_drill_questions,
    grade_aptitude_drill,
)

aptitude_drill_bp = Blueprint("aptitude_drill", __name__)


@aptitude_drill_bp.route("/aptitude-drill", methods=["GET"])
def aptitude_drill_page():
    category = (request.args.get("category") or "all").strip().lower()
    drill = get_aptitude_drill_questions(category=category, shuffle=False)
    return render_template("aptitude_drill.html", drill=drill)


@aptitude_drill_bp.route("/api/aptitude-drill/questions", methods=["GET"])
def api_get_aptitude_questions():
    category = (request.args.get("category") or "all").strip().lower()
    shuffle = str(request.args.get("shuffle") or "").strip().lower() in ("1", "true", "yes")
    try:
        drill = get_aptitude_drill_questions(category=category, shuffle=shuffle)
        return jsonify({"success": True, **drill}), 200
    except AptitudeDrillError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@aptitude_drill_bp.route("/api/aptitude-drill/grade", methods=["POST"])
def api_grade_aptitude_drill():
    payload = request.get_json(silent=True) or {}
    submissions = payload.get("answers") or []
    elapsed_seconds = payload.get("elapsed_seconds")
    try:
        report = grade_aptitude_drill(
            submissions=submissions,
            elapsed_seconds=elapsed_seconds,
        )
        return jsonify({"success": True, **report}), 200
    except AptitudeDrillError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
