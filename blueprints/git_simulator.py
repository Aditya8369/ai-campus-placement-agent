from flask import Blueprint, jsonify, render_template, request

from utils.git_simulator_engine import (
    GitSimulatorError,
    evaluate_git_command_submission,
    get_git_scenario,
    load_git_scenarios,
    sanitize_scenario_for_client,
)

git_simulator_bp = Blueprint("git_simulator", __name__)


@git_simulator_bp.route("/git-simulator", methods=["GET"])
def git_simulator_page():
    scenarios = load_git_scenarios()
    selected_id = (request.args.get("scenario") or "soft_reset_last_commit").strip().lower()
    active = sanitize_scenario_for_client(get_git_scenario(selected_id))
    return render_template(
        "git_simulator.html",
        scenarios=[sanitize_scenario_for_client(s) for s in scenarios],
        active_scenario=active,
    )


@git_simulator_bp.route("/api/git-simulator/scenarios", methods=["GET"])
def api_get_git_scenarios():
    scenarios = load_git_scenarios()
    sid = (request.args.get("scenario_id") or "").strip().lower()
    if sid:
        try:
            sc = sanitize_scenario_for_client(get_git_scenario(sid))
            return jsonify({"success": True, "scenario": sc}), 200
        except GitSimulatorError as exc:
            return jsonify({"success": False, "message": exc.message}), exc.status_code
    return (
        jsonify(
            {
                "success": True,
                "scenarios": [sanitize_scenario_for_client(s) for s in scenarios],
            }
        ),
        200,
    )


@git_simulator_bp.route("/api/git-simulator/evaluate", methods=["POST"])
def api_evaluate_git_command():
    payload = request.get_json(silent=True) or {}
    scenario_id = str(payload.get("scenario_id") or "soft_reset_last_commit")
    command = str(payload.get("command") or "")

    try:
        result = evaluate_git_command_submission(
            scenario_id=scenario_id,
            raw_command=command,
        )
        return jsonify({"success": True, **result}), 200
    except GitSimulatorError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
