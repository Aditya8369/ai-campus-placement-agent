import re
from flask import Blueprint, Response, jsonify, render_template, request

from utils.capacity_estimator_engine import (
    REFERENCE_LATENCY_CONSTANTS,
    CapacityEstimatorError,
    calculate_system_capacity,
)

capacity_estimator_bp = Blueprint("capacity_estimator", __name__)


@capacity_estimator_bp.route("/capacity-estimator", methods=["GET"])
def capacity_estimator_page():
    default_estimate = calculate_system_capacity(
        {
            "system_name": "Distributed URL Shortener & Analytics",
            "dau_millions": 10.0,
            "writes_per_user_per_day": 1.0,
            "read_to_write_ratio": 100.0,
            "peak_multiplier": 3.0,
            "metadata_payload_kb": 1.0,
            "media_attachment_mb": 0.0,
            "replication_factor": 3,
            "cache_hot_percent": 20.0,
        }
    )
    return render_template(
        "capacity_estimator.html",
        latency_constants=REFERENCE_LATENCY_CONSTANTS,
        estimate=default_estimate,
    )


@capacity_estimator_bp.route("/api/capacity-estimator/calculate", methods=["POST"])
def api_calculate_system_capacity():
    payload = request.get_json(silent=True) or {}
    try:
        estimate = calculate_system_capacity(payload)
        return jsonify({"success": True, "estimate": estimate}), 200
    except CapacityEstimatorError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@capacity_estimator_bp.route("/api/capacity-estimator/export.md", methods=["POST"])
def api_export_capacity_estimate_markdown():
    payload = request.get_json(silent=True) or {}
    try:
        estimate = calculate_system_capacity(payload)
        slug = (
            re.sub(r"[^A-Za-z0-9_-]+", "_", estimate["system_name"]).strip("_")
            or "System_Capacity"
        )
        return Response(
            estimate["markdown_report"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}_Capacity_Estimate.md"'
            },
        )
    except CapacityEstimatorError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
