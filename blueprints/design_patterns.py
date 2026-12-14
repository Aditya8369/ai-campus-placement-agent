from flask import Blueprint, jsonify, render_template, request

from utils.design_patterns_engine import (
    DesignPatternsError,
    filter_oop_design_patterns,
    generate_pattern_refactoring_quiz,
    grade_pattern_refactoring_quiz,
)

design_patterns_bp = Blueprint("design_patterns", __name__)


@design_patterns_bp.route("/design-patterns", methods=["GET"])
def design_patterns_page():
    catalog = filter_oop_design_patterns(gof_category="all", search_query="")
    initial_quiz = generate_pattern_refactoring_quiz(num_questions=5)
    return render_template(
        "design_patterns.html",
        catalog=catalog,
        initial_quiz=initial_quiz,
    )


@design_patterns_bp.route("/api/design-patterns", methods=["GET"])
def api_filter_design_patterns():
    cat = request.args.get("category", "all")
    q = request.args.get("q", "")
    try:
        catalog = filter_oop_design_patterns(gof_category=cat, search_query=q)
        return jsonify({"success": True, **catalog}), 200
    except DesignPatternsError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@design_patterns_bp.route("/api/design-patterns/quiz", methods=["GET"])
def api_get_design_patterns_quiz():
    try:
        count = int(request.args.get("count", 5))
    except ValueError:
        count = 5
    quiz = generate_pattern_refactoring_quiz(num_questions=count)
    return jsonify({"success": True, **quiz}), 200


@design_patterns_bp.route("/api/design-patterns/quiz/grade", methods=["POST"])
def api_grade_design_patterns_quiz():
    payload = request.get_json(silent=True) or {}
    submissions = payload.get("answers") or []
    try:
        graded = grade_pattern_refactoring_quiz(submissions=submissions)
        return jsonify({"success": True, **graded}), 200
    except DesignPatternsError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
