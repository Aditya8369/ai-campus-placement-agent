from flask import Blueprint, jsonify, render_template, request

from utils.sql_index_engine import (
    SqlIndexLabError,
    evaluate_sql_index_solution,
    get_sql_index_scenario,
    load_sql_index_scenarios,
)

sql_index_lab_bp = Blueprint("sql_index_lab", __name__)


@sql_index_lab_bp.route("/sql-index-lab", methods=["GET"])
def sql_index_lab_page():
    scenarios = load_sql_index_scenarios()
    selected_id = (request.args.get("scenario") or "composite_equality_range").strip().lower()
    active = get_sql_index_scenario(selected_id)
    return render_template(
        "sql_index_lab.html",
        scenarios=scenarios,
        active_scenario=active,
    )


@sql_index_lab_bp.route("/api/sql-index-lab/scenarios", methods=["GET"])
def api_get_sql_index_scenarios():
    scenarios = load_sql_index_scenarios()
    sid = (request.args.get("scenario_id") or "").strip().lower()
    if sid:
        try:
            sc = get_sql_index_scenario(sid)
            return jsonify({"success": True, "scenario": sc}), 200
        except SqlIndexLabError as exc:
            return jsonify({"success": False, "message": exc.message}), exc.status_code
    return jsonify({"success": True, "scenarios": scenarios}), 200


@sql_index_lab_bp.route("/api/sql-index-lab/analyze", methods=["POST"])
def api_analyze_sql_index():
    payload = request.get_json(silent=True) or {}
    scenario_id = str(payload.get("scenario_id") or "composite_equality_range")
    index_ddl = str(payload.get("index_ddl") or "")

    try:
        report = evaluate_sql_index_solution(
            scenario_id=scenario_id,
            index_ddl=index_ddl,
        )
        return jsonify({"success": True, "report": report}), 200
    except SqlIndexLabError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
