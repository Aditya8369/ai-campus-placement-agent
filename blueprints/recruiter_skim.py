"""
Recruiter 6-Second Resume Skim Blueprint (#2389)
=============================================
Serves an interactive, deterministic 6-second recruiter skim simulator that
emphasizes name, current role, education, top skills, and latest projects,
shows what is visible vs. likely missed, suggests concrete section moves/trims,
and never stores results unless explicitly saved by the student.
"""

from __future__ import annotations

import uuid
from typing import Optional

from flask import Blueprint, jsonify, render_template, request, session

from routes.common import _is_student_authorized, get_analysis
from utils.database import get_recent_analyses
from utils.recruiter_six_second_skim import (
    SAMPLE_SKIM_RESUME,
    RecruiterSkimError,
    delete_saved_skim_snapshot,
    list_saved_skim_snapshots,
    save_skim_snapshot,
    simulate_six_second_skim,
)

recruiter_skim_bp = Blueprint("recruiter_skim", __name__)


def _existing_skim_user_id() -> Optional[str]:
    uid = session.get("user_id") or session.get("student_id")
    return str(uid) if uid else None


def _ensure_skim_user_id() -> str:
    existing = _existing_skim_user_id()
    if existing:
        return existing
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@recruiter_skim_bp.route("/resume-skim", methods=["GET"])
def recruiter_skim_page():
    """
    Renders the 6-Second Recruiter Skim Simulator page.
    Prefills from an optional authorized `analysis_id` or displays the sample
    resume preview in-memory without writing simulation results to storage.
    """
    requested_analysis_id = (request.args.get("analysis_id") or "").strip()
    user_id = _existing_skim_user_id()

    prefill_text = ""
    prefill_role = ""
    if requested_analysis_id:
        record = get_analysis(requested_analysis_id)
        if record and _is_student_authorized(record):
            results = record.get("results") or {}
            prefill_text = (
                results.get("extracted_resume_text")
                or record.get("resume_text")
                or ""
            ).strip()
            prefill_role = (
                record.get("target_role")
                or results.get("target_role")
                or ""
            ).strip()

    saved_snapshots = (
        list_saved_skim_snapshots(user_id=user_id) if user_id else []
    )
    recent_analyses = get_recent_analyses(limit=10) if user_id else []
    initial_text = prefill_text or SAMPLE_SKIM_RESUME
    initial_simulation = simulate_six_second_skim(
        resume_text=initial_text,
        target_role=prefill_role,
    )

    return render_template(
        "recruiter_skim.html",
        initial_text=initial_text,
        initial_role=prefill_role,
        sample_resume=SAMPLE_SKIM_RESUME,
        simulation=initial_simulation,
        saved_snapshots=saved_snapshots,
        recent_analyses=recent_analyses,
        selected_analysis_id=requested_analysis_id,
    )


@recruiter_skim_bp.route("/api/resume-skim/simulate", methods=["POST"])
def api_simulate_recruiter_skim():
    """
    Runs deterministic 6-second skim simulation without making any AI call and
    without saving anything to storage.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    resume_text = payload.get("resume_text", "")
    target_role = str(payload.get("target_role") or "")

    try:
        simulation = simulate_six_second_skim(
            resume_text=resume_text,
            target_role=target_role,
        )
    except RecruiterSkimError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    return jsonify(
        {
            "success": True,
            "saved": False,
            "simulation": simulation,
        }
    ), 200


@recruiter_skim_bp.route("/api/resume-skim/save", methods=["POST"])
def api_save_recruiter_skim():
    """Explicit opt-in save endpoint invoked only when the student clicks Save."""
    user_id = _ensure_skim_user_id()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    try:
        saved = save_skim_snapshot(
            user_id=user_id,
            resume_text=payload.get("resume_text", ""),
            label=str(payload.get("label") or ""),
            target_role=str(payload.get("target_role") or ""),
        )
    except RecruiterSkimError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    return jsonify(
        {
            "success": True,
            "saved": True,
            "snapshot": saved,
        }
    ), 201


@recruiter_skim_bp.route("/api/resume-skim/saved", methods=["GET"])
def api_list_saved_recruiter_skims():
    """Returns snapshots previously saved by the current student."""
    user_id = _existing_skim_user_id()
    snapshots = list_saved_skim_snapshots(user_id=user_id) if user_id else []
    return jsonify(
        {
            "success": True,
            "count": len(snapshots),
            "snapshots": snapshots,
        }
    ), 200


@recruiter_skim_bp.route("/api/resume-skim/saved/<snapshot_id>", methods=["DELETE"])
def api_delete_saved_recruiter_skim(snapshot_id: str):
    """Deletes a student-saved skim snapshot."""
    user_id = _existing_skim_user_id()
    if not user_id:
        return jsonify({"success": False, "message": "Snapshot not found."}), 404
    deleted = delete_saved_skim_snapshot(user_id=user_id, snapshot_id=snapshot_id)
    if not deleted:
        return jsonify({"success": False, "message": "Snapshot not found."}), 404
    return jsonify({"success": True}), 200
