import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.streak_analytics import (
    CHECKIN_CATEGORIES,
    StreakTrackerError,
    build_streak_and_weekly_digest,
    record_daily_checkin,
    render_weekly_digest_markdown,
    save_weekly_goals,
)

streak_tracker_bp = Blueprint("streak_tracker", __name__)


def _resolve_streak_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@streak_tracker_bp.route("/streak-tracker", methods=["GET"])
def streak_tracker_page():
    user_id = _resolve_streak_user_id()
    digest = build_streak_and_weekly_digest(user_id=user_id)
    return render_template(
        "streak_tracker.html",
        digest=digest,
        categories=CHECKIN_CATEGORIES,
    )


@streak_tracker_bp.route("/api/streak/summary", methods=["GET"])
def api_get_streak_summary():
    user_id = _resolve_streak_user_id()
    digest = build_streak_and_weekly_digest(user_id=user_id)
    return jsonify({"success": True, **digest}), 200


@streak_tracker_bp.route("/api/streak/checkin", methods=["POST"])
def api_log_daily_checkin():
    user_id = _resolve_streak_user_id()
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        checkin = record_daily_checkin(
            user_id=user_id,
            category=payload.get("category", "dsa_coding"),
            minutes_spent=payload.get("minutes_spent", 30),
            note=payload.get("note", ""),
            checkin_date=payload.get("checkin_date") or None,
        )
        digest = build_streak_and_weekly_digest(user_id=user_id)
        return jsonify({"success": True, "checkin": checkin, **digest}), 201
    except StreakTrackerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@streak_tracker_bp.route("/api/streak/goals", methods=["POST"])
def api_update_weekly_goals():
    user_id = _resolve_streak_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        save_weekly_goals(user_id=user_id, goals_payload=payload)
        digest = build_streak_and_weekly_digest(user_id=user_id)
        return jsonify({"success": True, **digest}), 200
    except StreakTrackerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@streak_tracker_bp.route("/api/streak/export.md", methods=["GET"])
def api_export_streak_markdown():
    user_id = _resolve_streak_user_id()
    digest = build_streak_and_weekly_digest(user_id=user_id)
    md_content = render_weekly_digest_markdown(digest)
    return Response(
        md_content,
        mimetype="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="weekly_placement_digest.md"'
        },
    )
