import re
from flask import Blueprint, Response, jsonify, render_template, request

from utils.project_pitch_engine import (
    ProjectPitchError,
    build_four_part_project_pitch,
)

project_pitch_bp = Blueprint("project_pitch", __name__)


@project_pitch_bp.route("/project-pitch", methods=["GET"])
def project_pitch_page():
    return render_template("project_pitch.html")


@project_pitch_bp.route("/api/project-pitch/generate", methods=["POST"])
def api_generate_project_pitch():
    payload = request.get_json(silent=True) or {}
    try:
        pitch = build_four_part_project_pitch(payload)
        return jsonify({"success": True, "pitch": pitch}), 200
    except ProjectPitchError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@project_pitch_bp.route("/api/project-pitch/export.md", methods=["POST"])
def api_export_project_pitch_markdown():
    payload = request.get_json(silent=True) or {}
    try:
        pitch = build_four_part_project_pitch(payload)
        slug = (
            re.sub(r"[^A-Za-z0-9_-]+", "_", pitch["project_name"]).strip("_")
            or "Project"
        )
        return Response(
            pitch["markdown_export"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}_Interview_Pitch.md"'
            },
        )
    except ProjectPitchError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
