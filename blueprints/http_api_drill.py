from flask import Blueprint, jsonify, render_template, request

from utils.http_api_engine import (
    HttpApiDrillError,
    get_http_api_drill_scenarios,
    grade_http_api_drill,
)

http_api_drill_bp = Blueprint("http_api_drill", __name__)


@http_api_drill_bp.route("/http-api-drill", methods=["GET"])
def http_api_drill_page():
    category = (request.args.get("category") or "all").strip().lower()
    drill = get_http_api_drill_scenarios(category=category, shuffle=False)
    return render_template("http_api_drill.html", drill=drill)


@http_api_drill_bp.route("/api/http-drill/scenarios", methods=["GET"])
def api_get_http_drill_scenarios():
    category = (request.args.get("category") or "all").strip().lower()
    shuffle = str(request.args.get("shuffle") or "").strip().lower() in ("1", "true", "yes")
    try:
        drill = get_http_api_drill_scenarios(category=category, shuffle=shuffle)
        return jsonify({"success": True, **drill}), 200
    except HttpApiDrillError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@http_api_drill_bp.route("/api/http-drill/grade", methods=["POST"])
def api_grade_http_drill():
    payload = request.get_json(silent=True) or {}
    submissions = payload.get("answers") or payload.get("submissions") or []
    try:
        report = grade_http_api_drill(submissions=submissions)
        return jsonify({"success": True, **report}), 200
    except HttpApiDrillError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
