import re
from flask import Blueprint, Response, jsonify, render_template, request

from utils.cidr_subnet_engine import (
    COMMON_CIDR_PRESETS,
    CidrSubnetError,
    analyze_cidr_and_subnets,
)

cidr_calculator_bp = Blueprint("cidr_calculator", __name__)


@cidr_calculator_bp.route("/cidr-calculator", methods=["GET"])
def cidr_calculator_page():
    return render_template("cidr_calculator.html", presets=COMMON_CIDR_PRESETS)


@cidr_calculator_bp.route("/api/cidr/analyze", methods=["POST"])
def api_analyze_cidr():
    payload = request.get_json(silent=True) or {}
    try:
        report = analyze_cidr_and_subnets(
            raw_cidr=payload.get("cidr"),
            desired_subnets=payload.get("desired_subnets", 4),
        )
        return jsonify({"success": True, "report": report}), 200
    except CidrSubnetError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@cidr_calculator_bp.route("/api/cidr/export.md", methods=["POST"])
def api_export_cidr_markdown():
    payload = request.get_json(silent=True) or {}
    try:
        report = analyze_cidr_and_subnets(
            raw_cidr=payload.get("cidr"),
            desired_subnets=payload.get("desired_subnets", 4),
        )
        slug = (
            re.sub(r"[^A-Za-z0-9_-]+", "_", report["canonical_network"]).strip("_")
            or "CIDR_Subnet_Sheet"
        )
        return Response(
            report["markdown_export"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}.md"'
            },
        )
    except CidrSubnetError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code