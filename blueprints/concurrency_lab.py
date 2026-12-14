from flask import Blueprint, jsonify, render_template, request

from utils.concurrency_lab_engine import (
    ConcurrencyLabError,
    get_concurrency_scenarios,
    grade_concurrency_lab_submissions,
)

concurrency_lab_bp = Blueprint("concurrency_lab", __name__)


@concurrency_lab_bp.route("/concurrency-lab", methods=["GET"])
def concurrency_lab_page():
    category = (request.args.get("category") or "all").strip().lower()
    lab_data = get_concurrency_scenarios(category=category)
    return render_template("concurrency_lab.html", lab=lab_data)


@concurrency_lab_bp.route("/api/concurrency-lab/scenarios", methods=["GET"])
def api_get_concurrency_scenarios():
    category = (request.args.get("category") or "all").strip().lower()
    try:
        lab_data = get_concurrency_scenarios(category=category)
        return jsonify({"success": True, **lab_data}), 200
    except ConcurrencyLabError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@concurrency_lab_bp.route("/api/concurrency-lab/grade", methods=["POST"])
def api_grade_concurrency_lab():
    payload = request.get_json(silent=True) or {}
    submissions = payload.get("answers") or []
    try:
        graded = grade_concurrency_lab_submissions(submissions=submissions)
        return jsonify({"success": True, **graded}), 200
    except ConcurrencyLabError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
