import json
import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.star_story_store import (
    COMPETENCY_TAGS,
    StarStoryStoreError,
    analyze_star_weaknesses_and_metrics,
    create_star_story,
    delete_star_story,
    export_star_stories_backup,
    import_star_stories_backup,
    list_star_stories,
    update_star_story,
)

star_bank_bp = Blueprint("star_bank", __name__)


def _resolve_star_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@star_bank_bp.route("/star-bank", methods=["GET"])
def star_bank_page():
    user_id = _resolve_star_user_id()
    stories = list_star_stories(user_id=user_id)
    missing_metrics_count = sum(
        1 for s in stories if not s["diagnostics"]["has_quantified_outcome"]
    )
    return render_template(
        "star_bank.html",
        competencies=COMPETENCY_TAGS,
        stories=stories,
        missing_metrics_count=missing_metrics_count,
    )


@star_bank_bp.route("/api/star-stories", methods=["GET"])
def api_list_star_stories():
    user_id = _resolve_star_user_id()
    competency = request.args.get("competency", "all")
    missing_only = str(request.args.get("missing_metrics", "false")).lower() in ("true", "1")
    try:
        stories = list_star_stories(
            user_id=user_id,
            competency_filter=competency,
            only_missing_metrics=missing_only,
        )
        return jsonify({"success": True, "stories": stories}), 200
    except StarStoryStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@star_bank_bp.route("/api/star-stories", methods=["POST"])
def api_create_star_story():
    user_id = _resolve_star_user_id()
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        story = create_star_story(user_id=user_id, payload=payload)
        return jsonify({"success": True, "story": story}), 201
    except StarStoryStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@star_bank_bp.route("/api/star-stories/diagnose", methods=["POST"])
def api_diagnose_star_story():
    payload = request.get_json(silent=True) or {}
    diagnostics = analyze_star_weaknesses_and_metrics(
        situation=payload.get("situation", ""),
        task=payload.get("task", ""),
        action=payload.get("action", ""),
        result=payload.get("result", ""),
    )
    return jsonify({"success": True, "diagnostics": diagnostics}), 200


@star_bank_bp.route("/api/star-stories/<story_id>", methods=["PATCH", "PUT"])
def api_update_star_story(story_id: str):
    user_id = _resolve_star_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        updated = update_star_story(user_id=user_id, story_id=story_id, updates=payload)
        return jsonify({"success": True, "story": updated}), 200
    except StarStoryStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@star_bank_bp.route("/api/star-stories/<story_id>", methods=["DELETE"])
def api_delete_star_story(story_id: str):
    user_id = _resolve_star_user_id()
    deleted = delete_star_story(user_id=user_id, story_id=story_id)
    if not deleted:
        return jsonify({"success": False, "message": "STAR story not found."}), 404
    return jsonify({"success": True}), 200


@star_bank_bp.route("/api/star-stories/export", methods=["GET"])
def api_export_star_stories():
    user_id = _resolve_star_user_id()
    backup = export_star_stories_backup(user_id=user_id)
    if request.args.get("download") == "true":
        return Response(
            json.dumps(backup, indent=2, ensure_ascii=False),
            mimetype="application/json",
            headers={
                "Content-Disposition": "attachment; filename=star_story_bank_backup.json"
            },
        )
    return jsonify(backup), 200


@star_bank_bp.route("/api/star-stories/import", methods=["POST"])
def api_import_star_stories():
    user_id = _resolve_star_user_id()
    replace_existing = str(request.args.get("replace", "false")).lower() == "true"

    if "file" in request.files and request.files["file"].filename:
        raw_content = request.files["file"].read().decode("utf-8", errors="replace")
        replace_existing = request.form.get("replace_existing") in ("true", "1", "on")
    else:
        body = request.get_json(silent=True)
        if body is None:
            return jsonify({"success": False, "message": "No JSON backup provided."}), 400
        if isinstance(body, dict) and "replace_existing" in body:
            replace_existing = bool(body["replace_existing"])
        raw_content = body

    try:
        summary = import_star_stories_backup(
            user_id=user_id,
            raw_payload=raw_content,
            replace_existing=replace_existing,
        )
        return jsonify({"success": True, **summary}), 200
    except StarStoryStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
