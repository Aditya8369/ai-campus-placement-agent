"""
Reasonable Adjustments Guide Blueprint (#2377)
============================================
Provides the accessible interview adjustments guide and diagnosis-free polite
email request builder without storing medical details by default.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request

from utils.reasonable_adjustments_service import (
    build_adjustment_email_draft,
    load_adjustments_guide,
)

reasonable_adjustments_bp = Blueprint("reasonable_adjustments", __name__)


@reasonable_adjustments_bp.route("/adjustments-guide", methods=["GET"])
def adjustments_guide_page():
    """Render the accessible Reasonable Adjustments guide & email builder."""
    guide = load_adjustments_guide()
    initial_draft = build_adjustment_email_draft(["extra_time"], guide_data=guide)
    return render_template(
        "adjustments_guide.html",
        guide=guide,
        initial_draft=initial_draft,
    )


@reasonable_adjustments_bp.route("/api/adjustments-guide/draft", methods=["POST"])
def api_adjustments_guide_draft():
    """Statelessly build a polite, diagnosis-free email draft from selected needs."""
    payload = request.get_json(silent=True) or {}
    selected_needs = payload.get("selected_needs")
    if not isinstance(selected_needs, list):
        selected_needs = []

    draft = build_adjustment_email_draft(
        selected_needs,
        recipient_name=payload.get("recipient_name"),
        company_name=payload.get("company_name"),
        role_title=payload.get("role_title"),
        interview_stage=payload.get("interview_stage"),
        student_name=payload.get("student_name"),
        practical_note=payload.get("practical_note"),
    )
    return jsonify({"success": True, **draft}), 200
