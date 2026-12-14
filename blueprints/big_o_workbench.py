from flask import Blueprint, jsonify, render_template, request

from utils.big_o_engine import (
    ALGORITHM_CATEGORIES,
    BigOEngineError,
    filter_algorithm_catalog,
    generate_big_o_quiz,
    grade_big_o_quiz,
)

big_o_workbench_bp = Blueprint("big_o_workbench", __name__)


@big_o_workbench_bp.route("/big-o-workbench", methods=["GET"])
def big_o_workbench_page():
    initial_items = filter_algorithm_catalog(category="ALL", query="")
    return render_template(
        "big_o_workbench.html",
        categories=ALGORITHM_CATEGORIES,
        algorithms=initial_items,
    )


@big_o_workbench_bp.route("/api/big-o/catalog", methods=["GET"])
def api_get_big_o_catalog():
    category = request.args.get("category", "ALL")
    query = request.args.get("q", "")
    try:
        items = filter_algorithm_catalog(category=category, query=query)
        return (
            jsonify(
                {
                    "success": True,
                    "count": len(items),
                    "items": items,
                }
            ),
            200,
        )
    except BigOEngineError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@big_o_workbench_bp.route("/api/big-o/quiz/generate", methods=["POST"])
def api_generate_big_o_quiz():
    payload = request.get_json(silent=True) or {}
    category = str(payload.get("category") or "ALL")
    count = payload.get("count", 5)
    try:
        questions = generate_big_o_quiz(category=category, count=count)
        return (
            jsonify(
                {
                    "success": True,
                    "count": len(questions),
                    "questions": questions,
                }
            ),
            200,
        )
    except BigOEngineError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@big_o_workbench_bp.route("/api/big-o/quiz/submit", methods=["POST"])
def api_submit_big_o_quiz():
    payload = request.get_json(silent=True) or {}
    answers = payload.get("answers")
    try:
        report = grade_big_o_quiz(answers=answers)
        return jsonify({"success": True, "report": report}), 200
    except BigOEngineError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code