import re
from flask import Blueprint, Response, jsonify, render_template, request

from utils.star_story_engine import (
    COMPETENCY_TAGS,
    StarStoryError,
    analyze_and_format_star_story,
)

star_story_builder_bp = Blueprint("star_story_builder", __name__)


@star_story_builder_bp.route("/star-story-builder", methods=["GET"])
def star_story_builder_page():
    return render_template("star_story_builder.html", competencies=COMPETENCY_TAGS)


@star_story_builder_bp.route("/api/star-story/analyze", methods=["POST"])
def api_analyze_star_story():
    payload = request.get_json(silent=True) or {}
    try:
        report = analyze_and_format_star_story(payload)
        return jsonify({"success": True, "report": report}), 200
    except StarStoryError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@star_story_builder_bp.route("/api/star-story/export.md", methods=["POST"])
def api_export_star_story_markdown():
    payload = request.get_json(silent=True) or {}
    try:
        report = analyze_and_format_star_story(payload)
        slug = (
            re.sub(r"[^A-Za-z0-9_-]+", "_", report["story_title"]).strip("_")
            or "STAR_Behavioral_Story"
        )
        return Response(
            report["markdown_export"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}.md"'
            },
        )
    except StarStoryError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code