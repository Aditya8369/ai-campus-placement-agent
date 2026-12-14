import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.star_story_store import (
    LEADERSHIP_COMPETENCIES,
    StarStoryError,
    create_star_story,
    delete_star_story,
    list_star_stories,
    render_star_crib_sheet_markdown,
    update_star_story,
)

star_builder_bp = Blueprint("star_builder", __name__)


def _resolve_star_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@star_builder_bp.route("/star-builder", methods=["GET"])
def star_builder_page():
    user_id = _resolve_star_user_id()
    stories = list_star_stories(user_id=user_id)
    return render_template(
        "star_builder.html",
        competencies=LEADERSHIP_COMPETENCIES,
        stories=stories,
    )


@star_builder_bp.route("/api/star-stories", methods=["GET"])
def api_list_star_stories():
    user_id = _resolve_star_user_id()
    comp = request.args.get("competency", "all")
    try:
        stories = list_star_stories(user_id=user_id, competency_filter=comp)
        return jsonify({"success": True, "count": len(stories), "stories": stories}), 200
    except StarStoryError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@star_builder_bp.route("/api/star-stories", methods=["POST"])
def api_create_star_story():
    user_id = _resolve_star_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        created = create_star_story(user_id=user_id, payload=payload)
        return jsonify({"success": True, "story": created}), 201
    except StarStoryError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@star_builder_bp.route("/api/star-stories/<story_id>", methods=["PATCH", "PUT"])
def api_update_star_story(story_id: str):
    user_id = _resolve_star_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        updated = update_star_story(user_id=user_id, story_id=story_id, updates=payload)
        return jsonify({"success": True, "story": updated}), 200
    except StarStoryError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@star_builder_bp.route("/api/star-stories/<story_id>", methods=["DELETE"])
def api_delete_star_story(story_id: str):
    user_id = _resolve_star_user_id()
    deleted = delete_star_story(user_id=user_id, story_id=story_id)
    if not deleted:
        return jsonify({"success": False, "message": "STAR story not found."}), 404
    return jsonify({"success": True}), 200


@star_builder_bp.route("/api/star-stories/export.md", methods=["GET"])
def api_export_star_crib_sheet_markdown():
    user_id = _resolve_star_user_id()
    comp = request.args.get("competency", "all")
    try:
        stories = list_star_stories(user_id=user_id, competency_filter=comp)
        md_content = render_star_crib_sheet_markdown(stories)
        return Response(
            md_content,
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="behavioral_star_crib_sheet.md"'
            },
        )
    except StarStoryError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
