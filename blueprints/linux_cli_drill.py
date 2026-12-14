from flask import Blueprint, jsonify, render_template, request

from utils.linux_cli_engine import (
    LinuxCliDrillError,
    evaluate_linux_cli_submission,
    get_linux_cli_scenario,
    load_linux_cli_scenarios,
    sanitize_linux_scenario_for_client,
)

linux_cli_drill_bp = Blueprint("linux_cli_drill", __name__)


@linux_cli_drill_bp.route("/linux-cli-drill", methods=["GET"])
def linux_cli_drill_page():
    scenarios = load_linux_cli_scenarios()
    selected_id = (request.args.get("scenario") or "port_8000_conflict").strip().lower()
    active = sanitize_linux_scenario_for_client(get_linux_cli_scenario(selected_id))
    return render_template(
        "linux_cli_drill.html",
        scenarios=[sanitize_linux_scenario_for_client(s) for s in scenarios],
        active_scenario=active,
    )


@linux_cli_drill_bp.route("/api/linux-drill/scenarios", methods=["GET"])
def api_get_linux_scenarios():
    scenarios = load_linux_cli_scenarios()
    sid = (request.args.get("scenario_id") or "").strip().lower()
    if sid:
        try:
            sc = sanitize_linux_scenario_for_client(get_linux_cli_scenario(sid))
            return jsonify({"success": True, "scenario": sc}), 200
        except LinuxCliDrillError as exc:
            return jsonify({"success": False, "message": exc.message}), exc.status_code
    return (
        jsonify(
            {
                "success": True,
                "scenarios": [sanitize_linux_scenario_for_client(s) for s in scenarios],
            }
        ),
        200,
    )


@linux_cli_drill_bp.route("/api/linux-drill/evaluate", methods=["POST"])
def api_evaluate_linux_command():
    payload = request.get_json(silent=True) or {}
    scenario_id = str(payload.get("scenario_id") or "port_8000_conflict")
    command = str(payload.get("command") or "")

    try:
        result = evaluate_linux_cli_submission(
            scenario_id=scenario_id,
            raw_command=command,
        )
        return jsonify({"success": True, **result}), 200
    except LinuxCliDrillError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
