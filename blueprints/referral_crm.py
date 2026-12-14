import json
import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.referral_store import (
    FOLLOW_UP_THRESHOLD_DAYS,
    REFERRAL_STATUSES,
    ReferralStoreError,
    create_referral_record,
    delete_referral_record,
    export_referrals_json,
    import_referrals_json,
    list_referral_records,
    update_referral_record,
)

referral_crm_bp = Blueprint("referral_crm", __name__)


def _resolve_crm_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@referral_crm_bp.route("/referral-crm", methods=["GET"])
def referral_crm_page():
    user_id = _resolve_crm_user_id()
    referrals = list_referral_records(user_id=user_id)
    follow_up_due_count = sum(1 for r in referrals if r.get("is_follow_up_due"))
    referred_count = sum(1 for r in referrals if r.get("status") == "referred")
    return render_template(
        "referral_crm.html",
        statuses=REFERRAL_STATUSES,
        referrals=referrals,
        follow_up_due_count=follow_up_due_count,
        referred_count=referred_count,
        follow_up_days=FOLLOW_UP_THRESHOLD_DAYS,
    )


@referral_crm_bp.route("/api/referrals", methods=["GET"])
def api_list_referrals():
    user_id = _resolve_crm_user_id()
    status_filter = request.args.get("status", "all")
    search_query = request.args.get("q", "")
    due_only = str(request.args.get("follow_up_due", "false")).lower() in ("true", "1")
    try:
        items = list_referral_records(
            user_id=user_id,
            status_filter=status_filter,
            search_query=search_query,
            only_follow_up_due=due_only,
        )
        return jsonify({"success": True, "referrals": items}), 200
    except ReferralStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@referral_crm_bp.route("/api/referrals", methods=["POST"])
def api_create_referral():
    user_id = _resolve_crm_user_id()
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        created = create_referral_record(user_id=user_id, payload=payload)
        return jsonify({"success": True, "referral": created}), 201
    except ReferralStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@referral_crm_bp.route("/api/referrals/<referral_id>", methods=["PATCH", "PUT"])
def api_update_referral(referral_id: str):
    user_id = _resolve_crm_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        updated = update_referral_record(
            user_id=user_id,
            referral_id=referral_id,
            updates=payload,
        )
        return jsonify({"success": True, "referral": updated}), 200
    except ReferralStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@referral_crm_bp.route("/api/referrals/<referral_id>", methods=["DELETE"])
def api_delete_referral(referral_id: str):
    user_id = _resolve_crm_user_id()
    deleted = delete_referral_record(user_id=user_id, referral_id=referral_id)
    if not deleted:
        return jsonify({"success": False, "message": "Referral record not found."}), 404
    return jsonify({"success": True}), 200


@referral_crm_bp.route("/api/referrals/export", methods=["GET"])
def api_export_referrals():
    user_id = _resolve_crm_user_id()
    exported = export_referrals_json(user_id=user_id)
    if request.args.get("download") == "true":
        return Response(
            json.dumps(exported, indent=2, ensure_ascii=False),
            mimetype="application/json",
            headers={
                "Content-Disposition": "attachment; filename=referral_outreach_crm.json"
            },
        )
    return jsonify(exported), 200


@referral_crm_bp.route("/api/referrals/import", methods=["POST"])
def api_import_referrals():
    user_id = _resolve_crm_user_id()
    replace_existing = str(request.args.get("replace", "false")).lower() == "true"

    if "file" in request.files and request.files["file"].filename:
        raw_content = request.files["file"].read().decode("utf-8", errors="replace")
        replace_existing = request.form.get("replace_existing") in ("true", "1", "on")
    else:
        body = request.get_json(silent=True)
        if body is None:
            return jsonify({"success": False, "message": "No JSON file or payload provided."}), 400
        if isinstance(body, dict) and "replace_existing" in body:
            replace_existing = bool(body["replace_existing"])
        raw_content = body

    try:
        summary = import_referrals_json(
            user_id=user_id,
            raw_payload=raw_content,
            replace_existing=replace_existing,
        )
        return jsonify({"success": True, **summary}), 200
    except ReferralStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
