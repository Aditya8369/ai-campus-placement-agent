"""
International Resume Format Guide Blueprint (#2388)
=================================================
Serves the US Resume / UK CV / EU Europass comparison guide, scans current
resume text for Indian-format conventions to remove (photos, DOB, marital
status, family details, declarations), generates region-tailored conversion
tips, and persists ticked checklist progress across sessions.
"""

from __future__ import annotations

from typing import Optional, Tuple

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from routes.common import _is_student_authorized, get_analysis
from utils.database import get_analysis_by_id, get_recent_analyses
from utils.international_resume_service import (
    SAMPLE_INDIAN_RESUME,
    InternationalResumeDataError,
    generate_conversion_tips,
    get_international_checklist_state,
    load_international_resume_data,
    normalize_target_region,
    save_international_checklist_progress,
    scan_resume_for_abroad_warnings,
)

international_resume_bp = Blueprint("international_resume", __name__)


def _resolve_student_id() -> Optional[str]:
    uid = (
        flask_session.get("user_id")
        or getattr(g, "user_id", None)
        or flask_session.get("student_id")
    )
    if uid and str(uid).strip():
        return str(uid).strip()
    return None


def _load_available_resume_text(
    analysis_id: str,
    student_id: Optional[str],
) -> Tuple[str, str]:
    """
    Loads the student's current resume text from an authorized `analysis_id`
    (or their latest analysis if signed in) without mutating stored data.
    Returns `(resume_text, loaded_analysis_id)`.
    """
    if analysis_id:
        record = get_analysis(analysis_id)
        if record and _is_student_authorized(record):
            res = record.get("results") or {}
            text = (res.get("extracted_resume_text") or record.get("resume_text") or "").strip()
            if text:
                return text, analysis_id

    if student_id:
        recent = get_recent_analyses(limit=5)
        for item in recent:
            full = get_analysis_by_id(item["id"])
            if full and _is_student_authorized(full):
                res = full.get("results") or {}
                text = (res.get("extracted_resume_text") or full.get("resume_text") or "").strip()
                if text:
                    return text, str(item["id"])

    return "", ""


@international_resume_bp.route("/international-resume", methods=["GET"])
def international_resume_page():
    """Render the US Resume / UK CV / Europass comparison guide & checker."""
    dataset = load_international_resume_data()
    student_id = _resolve_student_id()
    requested_region = request.args.get("region")
    requested_analysis_id = (request.args.get("analysis_id") or "").strip()

    checklist_state = get_international_checklist_state(
        student_id=student_id,
        session_store=flask_session,
        target_region=requested_region,
        data=dataset,
    )
    active_region = checklist_state["target_region"]

    resume_text, active_analysis_id = _load_available_resume_text(
        requested_analysis_id,
        student_id,
    )
    warnings = scan_resume_for_abroad_warnings(
        resume_text,
        target_region=active_region,
        data=dataset,
    )
    conversion_tips = generate_conversion_tips(
        resume_text=resume_text,
        target_region=active_region,
        warnings=warnings,
        data=dataset,
    )
    recent_analyses = get_recent_analyses(limit=10) if student_id else []

    return render_template(
        "international_resume.html",
        dataset=dataset,
        active_region=active_region,
        checklist_state=checklist_state,
        resume_text=resume_text,
        has_resume_text=bool(resume_text.strip()),
        warnings=warnings,
        conversion_tips=conversion_tips,
        sample_indian_resume=SAMPLE_INDIAN_RESUME,
        recent_analyses=recent_analyses,
        selected_analysis_id=active_analysis_id or requested_analysis_id,
    )


@international_resume_bp.route("/api/international-resume/guide", methods=["GET"])
def api_international_resume_guide():
    """Return regions, differences, last_reviewed date, and saved checklist state."""
    try:
        dataset = load_international_resume_data()
    except InternationalResumeDataError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    student_id = _resolve_student_id()
    requested_region = request.args.get("region")
    checklist_state = get_international_checklist_state(
        student_id=student_id,
        session_store=flask_session,
        target_region=requested_region,
        data=dataset,
    )

    return jsonify(
        {
            "success": True,
            "title": dataset["title"],
            "last_reviewed": dataset["last_reviewed"],
            "review_note": dataset.get("review_note", ""),
            "regions": dataset["regions"],
            "comparison_dimensions": dataset.get("comparison_dimensions", []),
            "checklist_state": checklist_state,
        }
    ), 200


@international_resume_bp.route("/api/international-resume/analyze", methods=["POST"])
def api_analyze_international_resume():
    """Scan supplied resume text for regional warnings and return conversion tips."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    dataset = load_international_resume_data()
    target_region = normalize_target_region(payload.get("target_region"), data=dataset)
    resume_text = str(payload.get("resume_text") or "")

    warnings = scan_resume_for_abroad_warnings(
        resume_text,
        target_region=target_region,
        data=dataset,
    )
    tips = generate_conversion_tips(
        resume_text=resume_text,
        target_region=target_region,
        warnings=warnings,
        data=dataset,
    )
    region_info = next((r for r in dataset["regions"] if r["id"] == target_region), dataset["regions"][0])

    return jsonify(
        {
            "success": True,
            "target_region": target_region,
            "region_info": region_info,
            "has_resume_text": bool(resume_text.strip()),
            "warnings_count": len(warnings),
            "warnings": warnings,
            "conversion_tips": tips,
        }
    ), 200


@international_resume_bp.route("/api/international-resume/checklist", methods=["POST"])
def api_save_international_resume_checklist():
    """Persist ticked conversion checklist items and target region across sessions."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"success": False, "message": "JSON object payload is required."}), 400

    checked_ids = payload.get("checked_ids")
    if not isinstance(checked_ids, list):
        return jsonify({"success": False, "message": "checked_ids must be a list."}), 400

    student_id = _resolve_student_id()
    state = save_international_checklist_progress(
        checked_ids=checked_ids,
        student_id=student_id,
        session_store=flask_session,
        target_region=payload.get("target_region"),
    )
    return jsonify({"success": True, **state}), 200
