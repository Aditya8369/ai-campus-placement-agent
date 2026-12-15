import re
from flask import Blueprint, Response, jsonify, render_template, request

from utils.edge_case_engine import (
    EdgeCaseLabError,
    generate_edge_case_suite,
    load_edge_case_catalog,
)

edge_case_lab_bp = Blueprint("edge_case_lab", __name__)


def _as_bool(val, default: bool = True) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("1", "true", "yes", "on")


@edge_case_lab_bp.route("/edge-case-lab", methods=["GET"])
def edge_case_lab_page():
    selected_ds = (request.args.get("ds") or "arrays").strip().lower()
    suite = generate_edge_case_suite(data_structure=selected_ds)
    return render_template("edge_case_lab.html", suite=suite)


@edge_case_lab_bp.route("/api/edge-case-lab/catalog", methods=["GET"])
def api_get_edge_case_catalog():
    catalog = load_edge_case_catalog()
    structures = {
        k: v["label"] for k, v in catalog.get("data_structures", {}).items()
    }
    return jsonify({"success": True, "data_structures": structures}), 200


@edge_case_lab_bp.route("/api/edge-case-lab/generate", methods=["POST"])
def api_generate_edge_case_suite():
    payload = request.get_json(silent=True) or {}
    ds = str(payload.get("data_structure") or "arrays")

    try:
        suite = generate_edge_case_suite(
            data_structure=ds,
            allow_negatives=_as_bool(payload.get("allow_negatives"), True),
            allow_duplicates=_as_bool(payload.get("allow_duplicates"), True),
            allow_empty=_as_bool(payload.get("allow_empty"), True),
            include_large_scale=_as_bool(payload.get("include_large_scale"), True),
        )
        return jsonify({"success": True, "suite": suite}), 200
    except EdgeCaseLabError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@edge_case_lab_bp.route("/api/edge-case-lab/export.md", methods=["POST"])
def api_export_edge_case_markdown():
    payload = request.get_json(silent=True) or {}
    ds = str(payload.get("data_structure") or "arrays")

    try:
        suite = generate_edge_case_suite(
            data_structure=ds,
            allow_negatives=_as_bool(payload.get("allow_negatives"), True),
            allow_duplicates=_as_bool(payload.get("allow_duplicates"), True),
            allow_empty=_as_bool(payload.get("allow_empty"), True),
            include_large_scale=_as_bool(payload.get("include_large_scale"), True),
        )
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", suite["data_structure"]).strip("_") or "OA"
        return Response(
            suite["markdown_export"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}_OA_Edge_Cases.md"'
            },
        )
    except EdgeCaseLabError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
