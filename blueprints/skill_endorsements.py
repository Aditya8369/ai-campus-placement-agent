"""
Peer & Teacher Skill Endorsements Blueprint (#2372)
===================================================
Provides:
- Public no-account endorsement submission form (`GET/POST /endorse/<token>`)
- Authenticated/student endorsement management endpoints (`/api/skill-endorsements/...`)
"""

from __future__ import annotations

from flask import (
    Blueprint,
    g,
    jsonify,
    render_template,
    request,
    session as flask_session,
)

from utils.csrf import csrf
from utils.skill_endorsements_service import (
    SkillEndorsementError,
    approve_endorsement,
    create_endorsement_invite_link,
    get_endorsement_link_by_token,
    get_student_endorsement_dashboard,
    get_visible_endorsements,
    hide_endorsement,
    remove_endorsement,
    revoke_endorsement_link,
    submit_endorsement_by_token,
)

skill_endorsements_bp = Blueprint("skill_endorsements", __name__)


def _resolve_student_id() -> str:
    uid = (
        flask_session.get("user_id")
        or getattr(g, "user_id", None)
        or flask_session.get("student_id")
    )
    if uid and str(uid).strip():
        return str(uid).strip()
    return "default_student"


@skill_endorsements_bp.route("/endorse/<token>", methods=["GET"])
def public_endorse_skill_page(token: str):
    """Public invite page allowing teachers or peers to endorse without an account."""
    try:
        link = get_endorsement_link_by_token(token)
        return render_template("endorse_skill.html", link=link, error_message=None), 200
    except SkillEndorsementError as exc:
        return (
            render_template("endorse_skill.html", link=None, error_message=exc.message),
            exc.status_code,
        )


@csrf.exempt
@skill_endorsements_bp.route("/endorse/<token>", methods=["POST"])
def public_submit_endorsement(token: str):
    """Accept an endorsement submission without requiring an endorser account."""
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        created = submit_endorsement_by_token(
            token,
            skill_name=payload.get("skill_name") or "",
            endorser_name=payload.get("endorser_name") or "",
            relationship=payload.get("relationship") or "",
            comment=payload.get("comment") or "",
        )
        return (
            jsonify(
                {
                    "success": True,
                    "message": "Endorsement submitted and awaiting student approval.",
                    "endorsement": created,
                }
            ),
            201,
        )
    except SkillEndorsementError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code


@skill_endorsements_bp.route("/api/skill-endorsements", methods=["GET"])
def api_get_student_endorsements():
    """Return student's invite links, pending queue, and approved/hidden endorsements."""
    student_id = _resolve_student_id()
    dashboard = get_student_endorsement_dashboard(
        student_id,
        base_url=request.host_url.rstrip("/"),
    )
    visible = get_visible_endorsements(student_id)
    return jsonify({"success": True, **dashboard, "visible": visible}), 200


@skill_endorsements_bp.route("/api/skill-endorsements/links", methods=["POST"])
def api_create_endorsement_link():
    """Create a revocable invite link for specific target skills."""
    student_id = _resolve_student_id()
    payload = request.get_json(silent=True) or {}
    try:
        link = create_endorsement_invite_link(
            student_id,
            payload.get("skills") or payload.get("target_skills") or [],
            student_display_name=payload.get("student_display_name") or "",
            relationship_hint=payload.get("relationship_hint") or "",
        )
        return jsonify({"success": True, "link": link}), 201
    except SkillEndorsementError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code


@skill_endorsements_bp.route("/api/skill-endorsements/links/<link_id>/revoke", methods=["POST"])
def api_revoke_endorsement_link(link_id: str):
    """Revoke an existing endorsement invite link."""
    student_id = _resolve_student_id()
    try:
        revoked = revoke_endorsement_link(student_id, link_id)
        return jsonify({"success": True, **revoked}), 200
    except SkillEndorsementError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code


@skill_endorsements_bp.route("/api/skill-endorsements/<endorsement_id>/approve", methods=["POST"])
def api_approve_endorsement(endorsement_id: str):
    """Approve an endorsement so it appears on profile and resume analysis."""
    student_id = _resolve_student_id()
    try:
        updated = approve_endorsement(student_id, endorsement_id)
        return jsonify({"success": True, "endorsement": updated}), 200
    except SkillEndorsementError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code


@skill_endorsements_bp.route("/api/skill-endorsements/<endorsement_id>/hide", methods=["POST"])
def api_hide_endorsement(endorsement_id: str):
    """Hide an approved endorsement from public profile and resume analysis."""
    student_id = _resolve_student_id()
    try:
        updated = hide_endorsement(student_id, endorsement_id)
        return jsonify({"success": True, "endorsement": updated}), 200
    except SkillEndorsementError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code


@skill_endorsements_bp.route("/api/skill-endorsements/<endorsement_id>/remove", methods=["POST", "DELETE"])
def api_remove_endorsement(endorsement_id: str):
    """Remove an endorsement completely."""
    student_id = _resolve_student_id()
    try:
        res = remove_endorsement(student_id, endorsement_id)
        return jsonify({"success": True, **res}), 200
    except SkillEndorsementError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code
