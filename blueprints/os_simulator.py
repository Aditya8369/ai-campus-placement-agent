from flask import Blueprint, jsonify, render_template, request

from utils.os_algorithms_engine import (
    OsAlgorithmsError,
    simulate_cpu_scheduling,
    simulate_page_replacement_suite,
)

os_simulator_bp = Blueprint("os_simulator", __name__)


@os_simulator_bp.route("/os-simulator", methods=["GET"])
def os_simulator_page():
    return render_template("os_simulator.html")


@os_simulator_bp.route("/api/os-simulator/schedule", methods=["POST"])
def api_run_cpu_scheduler():
    payload = request.get_json(silent=True) or {}
    try:
        report = simulate_cpu_scheduling(
            algorithm=str(payload.get("algorithm") or "FCFS"),
            raw_processes=payload.get("processes") or [],
            time_quantum=payload.get("time_quantum", 2),
        )
        return jsonify({"success": True, "report": report}), 200
    except OsAlgorithmsError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@os_simulator_bp.route("/api/os-simulator/page-replacement", methods=["POST"])
def api_run_page_replacement():
    payload = request.get_json(silent=True) or {}
    try:
        report = simulate_page_replacement_suite(
            raw_references=payload.get("reference_string"),
            frame_count=payload.get("frame_count", 3),
            selected_policy=str(payload.get("policy") or "ALL"),
        )
        return jsonify({"success": True, "report": report}), 200
    except OsAlgorithmsError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code