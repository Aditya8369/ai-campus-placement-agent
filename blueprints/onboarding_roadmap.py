import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.onboarding_roadmap_store import (
    ONBOARDING_PHASES,
    OnboardingRoadmapError,
    add_custom_onboarding_milestone,
    delete_onboarding_milestone,
    get_onboarding_roadmap_state,
    render_onboarding_brag_doc_markdown,
    update_onboarding_milestone,
)

onboarding_roadmap_bp = Blueprint("onboarding_roadmap", __name__)


def _resolve_onboarding_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@onboarding_roadmap_bp.route("/onboarding-roadmap", methods=["GET"])
def onboarding_roadmap_page():
    user_id = _resolve_onboarding_user_id()
    state = get_onboarding_roadmap_state(user_id=user_id)
    return render_template(
        "onboarding_roadmap.html",
        phases_meta=ONBOARDING_PHASES,
        roadmap=state,
    )


@onboarding_roadmap_bp.route("/api/onboarding-roadmap/milestones", methods=["GET"])
def api_get_onboarding_milestones():
    user_id = _resolve_onboarding_user_id()
    state = get_onboarding_roadmap_state(user_id=user_id)
    return jsonify({"success": True, "roadmap": state}), 200


@onboarding_roadmap_bp.route("/api/onboarding-roadmap/milestones", methods=["POST"])
def api_add_custom_onboarding_milestone():
    user_id = _resolve_onboarding_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        created = add_custom_onboarding_milestone(user_id=user_id, payload=payload)
        state = get_onboarding_roadmap_state(user_id=user_id)
        return jsonify({"success": True, "milestone": created, "roadmap": state}), 201
    except OnboardingRoadmapError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@onboarding_roadmap_bp.route("/api/onboarding-roadmap/milestones/<milestone_id>", methods=["PATCH"])
def api_update_onboarding_milestone(milestone_id: str):
    user_id = _resolve_onboarding_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        updated = update_onboarding_milestone(
            user_id=user_id,
            milestone_id=milestone_id,
            updates=payload,
        )
        state = get_onboarding_roadmap_state(user_id=user_id)
        return jsonify({"success": True, "milestone": updated, "roadmap": state}), 200
    except OnboardingRoadmapError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@onboarding_roadmap_bp.route("/api/onboarding-roadmap/milestones/<milestone_id>", methods=["DELETE"])
def api_delete_onboarding_milestone(milestone_id: str):
    user_id = _resolve_onboarding_user_id()
    deleted = delete_onboarding_milestone(user_id=user_id, milestone_id=milestone_id)
    if not deleted:
        return jsonify({"success": False, "message": "Milestone not found."}), 404
    state = get_onboarding_roadmap_state(user_id=user_id)
    return jsonify({"success": True, "roadmap": state}), 200


@onboarding_roadmap_bp.route("/api/onboarding-roadmap/export.md", methods=["GET"])
def api_export_onboarding_brag_doc_markdown():
    user_id = _resolve_onboarding_user_id()
    engineer_name = (request.args.get("name") or "New-Grad / Intern Engineer").strip()[:100]
    state = get_onboarding_roadmap_state(user_id=user_id)
    md_content = render_onboarding_brag_doc_markdown(state, engineer_name=engineer_name)
    return Response(
        md_content,
        mimetype="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="first_90_days_brag_doc.md"'
        },
    )
