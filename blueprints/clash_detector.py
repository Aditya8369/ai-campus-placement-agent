import uuid
from datetime import date, timedelta
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.schedule_clash_engine import (
    STAGE_LABELS,
    TIGHT_TRANSITION_BUFFER_MINUTES,
    ScheduleClashError,
    detect_schedule_clashes,
    load_readonly_application_drives,
    render_clash_resolution_markdown,
)

clash_detector_bp = Blueprint("clash_detector", __name__)


def _resolve_clash_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@clash_detector_bp.route("/clash-detector", methods=["GET"])
def clash_detector_page():
    user_id = _resolve_clash_user_id()
    readonly_events = load_readonly_application_drives(user_id=user_id)
    d1 = (date.today() + timedelta(days=4)).isoformat()
    d2 = (date.today() + timedelta(days=6)).isoformat()

    seed_events = readonly_events or [
        {
            "event_id": "drv-1",
            "company": "Google",
            "round_name": "Online Coding Assessment",
            "stage": "online_assessment",
            "drive_date": d1,
            "start_time": "10:00",
            "end_time": "11:30",
            "priority_tier": 1,
            "mode": "Online Portal",
        },
        {
            "event_id": "drv-2",
            "company": "Microsoft",
            "round_name": "Technical Interview Round 1",
            "stage": "technical_interview",
            "drive_date": d1,
            "start_time": "11:00",
            "end_time": "12:00",
            "priority_tier": 1,
            "mode": "Microsoft Teams",
        },
        {
            "event_id": "drv-3",
            "company": "Amazon",
            "round_name": "SDE-1 OA",
            "stage": "online_assessment",
            "drive_date": d1,
            "start_time": "12:15",
            "end_time": "13:45",
            "priority_tier": 2,
            "mode": "HackerRank",
        },
        {
            "event_id": "drv-4",
            "company": "Atlassian",
            "round_name": "System Design & Values",
            "stage": "final_hr",
            "drive_date": d2,
            "start_time": "14:00",
            "end_time": "15:00",
            "priority_tier": 1,
            "mode": "Zoom",
        },
    ]

    initial_analysis = detect_schedule_clashes(seed_events)
    return render_template(
        "clash_detector.html",
        stages=STAGE_LABELS,
        buffer_minutes=TIGHT_TRANSITION_BUFFER_MINUTES,
        initial_analysis=initial_analysis,
    )


@clash_detector_bp.route("/api/drives/detect-clashes", methods=["POST"])
def api_detect_drive_clashes():
    payload = request.get_json(silent=True) or {}
    raw_events = payload.get("events") or []
    try:
        analysis = detect_schedule_clashes(raw_events)
        return jsonify({"success": True, **analysis}), 200
    except ScheduleClashError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@clash_detector_bp.route("/api/drives/export-plan.md", methods=["POST"])
def api_export_clash_resolution_plan():
    payload = request.get_json(silent=True) or {}
    raw_events = payload.get("events") or []
    try:
        analysis = detect_schedule_clashes(raw_events)
        md_content = render_clash_resolution_markdown(analysis)
        return Response(
            md_content,
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="drive_clash_resolution_plan.md"'
            },
        )
    except ScheduleClashError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
