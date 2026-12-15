import re
import uuid
from datetime import date, timedelta
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.drive_logistics_engine import (
    DRESS_CODE_OPTIONS,
    DRIVE_MODES,
    DriveLogisticsError,
    create_logistics_plan,
    delete_logistics_plan,
    get_logistics_plan_by_id,
    list_logistics_plans,
    normalize_logistics_payload,
    render_printable_itinerary_markdown,
    update_logistics_plan,
)

drive_logistics_bp = Blueprint("drive_logistics", __name__)


def _resolve_logistics_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@drive_logistics_bp.route("/drive-logistics", methods=["GET"])
def drive_logistics_page():
    user_id = _resolve_logistics_user_id()
    plans = list_logistics_plans(user_id=user_id)
    default_date = (date.today() + timedelta(days=5)).isoformat()
    initial_preview = normalize_logistics_payload(
        {
            "company_name": "Campus Recruiter",
            "venue_name": "Host College Auditorium",
            "drive_mode": "pool_campus",
            "dress_code": "business_formal",
            "drive_date": default_date,
            "reporting_time": "08:30",
            "commute_minutes": 45,
            "buffer_minutes": 30,
            "morning_prep_minutes": 60,
            "transport_mode": "Metro / Cab",
        }
    )
    return render_template(
        "drive_logistics.html",
        drive_modes=DRIVE_MODES,
        dress_codes=DRESS_CODE_OPTIONS,
        plans=plans,
        initial_preview=initial_preview,
        default_date=default_date,
    )


@drive_logistics_bp.route("/api/drive-logistics/preview", methods=["POST"])
def api_preview_drive_logistics():
    payload = request.get_json(silent=True) or {}
    try:
        preview = normalize_logistics_payload(payload)
        preview["markdown_itinerary"] = render_printable_itinerary_markdown(preview)
        return jsonify({"success": True, "plan": preview}), 200
    except DriveLogisticsError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@drive_logistics_bp.route("/api/drive-logistics/plans", methods=["GET"])
def api_list_drive_logistics_plans():
    user_id = _resolve_logistics_user_id()
    plans = list_logistics_plans(user_id=user_id)
    return jsonify({"success": True, "count": len(plans), "plans": plans}), 200


@drive_logistics_bp.route("/api/drive-logistics/plans", methods=["POST"])
def api_create_drive_logistics_plan():
    user_id = _resolve_logistics_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        saved = create_logistics_plan(user_id=user_id, payload=payload)
        return jsonify({"success": True, "plan": saved}), 201
    except DriveLogisticsError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@drive_logistics_bp.route("/api/drive-logistics/plans/<plan_id>", methods=["PATCH", "PUT"])
def api_update_drive_logistics_plan(plan_id: str):
    user_id = _resolve_logistics_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        updated = update_logistics_plan(user_id=user_id, plan_id=plan_id, updates=payload)
        return jsonify({"success": True, "plan": updated}), 200
    except DriveLogisticsError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@drive_logistics_bp.route("/api/drive-logistics/plans/<plan_id>", methods=["DELETE"])
def api_delete_drive_logistics_plan(plan_id: str):
    user_id = _resolve_logistics_user_id()
    deleted = delete_logistics_plan(user_id=user_id, plan_id=plan_id)
    if not deleted:
        return jsonify({"success": False, "message": "Logistics plan not found."}), 404
    return jsonify({"success": True}), 200


@drive_logistics_bp.route("/api/drive-logistics/plans/<plan_id>/export.md", methods=["GET"])
def api_export_drive_logistics_markdown(plan_id: str):
    user_id = _resolve_logistics_user_id()
    try:
        plan = get_logistics_plan_by_id(user_id=user_id, plan_id=plan_id)
        slug = (
            re.sub(r"[^A-Za-z0-9_-]+", "_", plan["company_name"]).strip("_")
            or "Campus_Drive"
        )
        return Response(
            plan["markdown_itinerary"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}_Drive_Itinerary.md"'
            },
        )
    except DriveLogisticsError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
