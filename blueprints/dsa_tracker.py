import json
import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.dsa_readiness import (
    DSATrackerError,
    compute_company_oa_readiness,
    save_bulk_topic_progress,
    upsert_topic_progress,
)

dsa_tracker_bp = Blueprint("dsa_tracker", __name__)


def _resolve_dsa_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@dsa_tracker_bp.route("/dsa-tracker", methods=["GET"])
def dsa_tracker_page():
    user_id = _resolve_dsa_user_id()
    company = (request.args.get("company") or "General SDE").strip()
    report = compute_company_oa_readiness(user_id=user_id, company_name=company)
    return render_template("dsa_tracker.html", report=report)


@dsa_tracker_bp.route("/api/dsa/readiness", methods=["GET"])
def api_get_dsa_readiness():
    user_id = _resolve_dsa_user_id()
    company = (request.args.get("company") or "General SDE").strip()
    try:
        report = compute_company_oa_readiness(user_id=user_id, company_name=company)
        return jsonify({"success": True, **report}), 200
    except DSATrackerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@dsa_tracker_bp.route("/api/dsa/progress", methods=["POST"])
def api_save_dsa_progress():
    user_id = _resolve_dsa_user_id()
    payload = request.get_json(silent=True) or {}
    company = (payload.get("company") or "General SDE").strip()

    try:
        if isinstance(payload.get("topics"), list):
            save_bulk_topic_progress(user_id=user_id, entries=payload["topics"])
        else:
            upsert_topic_progress(
                user_id=user_id,
                topic_id=payload.get("topic_id", ""),
                easy_solved=payload.get("easy_solved", 0),
                medium_solved=payload.get("medium_solved", 0),
                hard_solved=payload.get("hard_solved", 0),
            )
        report = compute_company_oa_readiness(user_id=user_id, company_name=company)
        return jsonify({"success": True, **report}), 200
    except DSATrackerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@dsa_tracker_bp.route("/api/dsa/export", methods=["GET"])
def api_export_dsa_report():
    user_id = _resolve_dsa_user_id()
    company = (request.args.get("company") or "General SDE").strip()
    report = compute_company_oa_readiness(user_id=user_id, company_name=company)
    safe_slug = "".join(c if c.isalnum() else "_" for c in report["company"]).strip("_")
    return Response(
        json.dumps(report, indent=2, ensure_ascii=False),
        mimetype="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="dsa_oa_readiness_{safe_slug}.json"'
        },
    )
