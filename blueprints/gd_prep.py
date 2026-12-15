import re
from flask import Blueprint, Response, jsonify, render_template, request

from utils.gd_prep_engine import (
    GDPrepError,
    build_structured_gd_brief,
    filter_gd_topics,
)

gd_prep_bp = Blueprint("gd_prep", __name__)


@gd_prep_bp.route("/gd-prep", methods=["GET"])
def gd_prep_page():
    catalog = filter_gd_topics(category="all", search_query="")
    initial_topic_id = catalog["topics"][0]["id"] if catalog["topics"] else "ai_entry_level_jobs"
    initial_brief = build_structured_gd_brief(topic_id=initial_topic_id, stance="balanced")
    return render_template(
        "gd_prep.html",
        catalog=catalog,
        initial_brief=initial_brief,
    )


@gd_prep_bp.route("/api/gd-prep/topics", methods=["GET"])
def api_filter_gd_topics():
    category = request.args.get("category", "all")
    q = request.args.get("q", "")
    try:
        result = filter_gd_topics(category=category, search_query=q)
        return jsonify({"success": True, **result}), 200
    except GDPrepError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@gd_prep_bp.route("/api/gd-prep/brief", methods=["POST"])
def api_generate_gd_brief():
    payload = request.get_json(silent=True) or {}
    topic_id = str(payload.get("topic_id") or "ai_entry_level_jobs")
    stance = str(payload.get("stance") or "balanced")
    custom_notes = str(payload.get("custom_notes") or "")

    try:
        brief = build_structured_gd_brief(
            topic_id=topic_id,
            stance=stance,
            custom_notes=custom_notes,
        )
        return jsonify({"success": True, "brief": brief}), 200
    except GDPrepError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@gd_prep_bp.route("/api/gd-prep/export.md", methods=["POST"])
def api_export_gd_brief_markdown():
    payload = request.get_json(silent=True) or {}
    topic_id = str(payload.get("topic_id") or "ai_entry_level_jobs")
    stance = str(payload.get("stance") or "balanced")
    custom_notes = str(payload.get("custom_notes") or "")

    try:
        brief = build_structured_gd_brief(
            topic_id=topic_id,
            stance=stance,
            custom_notes=custom_notes,
        )
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", brief["topic_id"]).strip("_") or "GD_Brief"
        return Response(
            brief["markdown_export"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}_GD_Brief.md"'
            },
        )
    except GDPrepError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
