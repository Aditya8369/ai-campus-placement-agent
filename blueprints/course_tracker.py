"""
Course Progress Tracker Blueprint (#2233)
=========================================
Allows signed-in students to record self-paced courses with platform, link,
target skill, and progress percentage (0-100), surfaces completed courses &
linked skill statuses on the roadmap, and suggests a copyable resume bullet
when a course reaches 100% completion.
"""

from __future__ import annotations

from typing import Optional

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from utils.course_tracker_service import (
    RECOMMENDED_PLATFORMS,
    CourseTrackerValidationError,
    create_student_course,
    delete_student_course,
    get_course_tracker_summary,
    list_student_courses,
    update_student_course,
)

course_tracker_bp = Blueprint("course_tracker", __name__)


def _resolve_authenticated_user_id() -> Optional[str]:
    uid = flask_session.get("user_id") or getattr(g, "user_id", None) or flask_session.get("student_id")
    if uid and str(uid).strip():
        return str(uid).strip()
    return None


@course_tracker_bp.route("/courses", methods=["GET"])
def course_tracker_page():
    """Render the dedicated Course Progress Tracker & Roadmap Linkage page."""
    student_id = _resolve_authenticated_user_id()
    summary = (
        get_course_tracker_summary(student_id=student_id)
        if student_id
        else get_course_tracker_summary(courses=[])
    )
    return render_template(
        "course_tracker.html",
        is_authenticated=bool(student_id),
        summary=summary,
        platforms=RECOMMENDED_PLATFORMS,
    )


@course_tracker_bp.route("/api/courses", methods=["GET"])
def api_list_courses():
    """List tracked courses, linked skill statuses, and completion stats for the signed-in student."""
    student_id = _resolve_authenticated_user_id()
    if not student_id:
        return jsonify({"success": False, "error": "Authentication required."}), 401

    status_filter = (request.args.get("status") or "").strip() or None
    skill_filter = (request.args.get("skill") or "").strip() or None
    all_courses = list_student_courses(student_id)
    summary = get_course_tracker_summary(courses=all_courses)
    filtered_courses = (
        list_student_courses(student_id, status_filter=status_filter, skill_filter=skill_filter)
        if (status_filter or skill_filter)
        else all_courses
    )

    return (
        jsonify(
            {
                "success": True,
                "courses": filtered_courses,
                "completed_courses": summary["completed_courses"],
                "skill_progress_map": summary["skill_progress_map"],
                "linked_skills": summary["linked_skills"],
                "stats": summary["stats"],
            }
        ),
        200,
    )


@course_tracker_bp.route("/api/courses", methods=["POST"])
def api_create_course():
    """Create a new tracked course for the signed-in student."""
    student_id = _resolve_authenticated_user_id()
    if not student_id:
        return jsonify({"success": False, "error": "Authentication required."}), 401

    payload = request.get_json(silent=True) or {}
    try:
        created = create_student_course(
            student_id=student_id,
            course_title=payload.get("course_title", ""),
            platform=payload.get("platform", ""),
            course_url=payload.get("course_url", ""),
            target_skill=payload.get("target_skill", ""),
            progress_pct=payload.get("progress_pct", 0),
            notes=payload.get("notes", ""),
            resume_line=payload.get("resume_line"),
        )
    except CourseTrackerValidationError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400

    summary = get_course_tracker_summary(student_id=student_id)
    return (
        jsonify(
            {
                "success": True,
                "course": created,
                "suggested_resume_line": created.get("suggested_resume_line"),
                "completed_courses": summary["completed_courses"],
                "skill_progress_map": summary["skill_progress_map"],
                "linked_skills": summary["linked_skills"],
                "stats": summary["stats"],
            }
        ),
        201,
    )


@course_tracker_bp.route("/api/courses/<course_id>", methods=["PATCH", "PUT"])
def api_update_course(course_id: str):
    """Update a tracked course's fields or completion percentage."""
    student_id = _resolve_authenticated_user_id()
    if not student_id:
        return jsonify({"success": False, "error": "Authentication required."}), 401

    payload = request.get_json(silent=True) or {}
    try:
        updated = update_student_course(student_id=student_id, course_id=course_id, updates=payload)
    except CourseTrackerValidationError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400

    if not updated:
        return jsonify({"success": False, "error": "Course not found."}), 404

    summary = get_course_tracker_summary(student_id=student_id)
    return (
        jsonify(
            {
                "success": True,
                "course": updated,
                "suggested_resume_line": updated.get("suggested_resume_line"),
                "completed_courses": summary["completed_courses"],
                "skill_progress_map": summary["skill_progress_map"],
                "linked_skills": summary["linked_skills"],
                "stats": summary["stats"],
            }
        ),
        200,
    )


@course_tracker_bp.route("/api/courses/<course_id>", methods=["DELETE"])
def api_delete_course(course_id: str):
    """Delete a tracked course owned by the signed-in student."""
    student_id = _resolve_authenticated_user_id()
    if not student_id:
        return jsonify({"success": False, "error": "Authentication required."}), 401

    deleted = delete_student_course(student_id=student_id, course_id=course_id)
    if not deleted:
        return jsonify({"success": False, "error": "Course not found."}), 404

    summary = get_course_tracker_summary(student_id=student_id)
    return (
        jsonify(
            {
                "success": True,
                "deleted_id": course_id,
                "completed_courses": summary["completed_courses"],
                "skill_progress_map": summary["skill_progress_map"],
                "linked_skills": summary["linked_skills"],
                "stats": summary["stats"],
            }
        ),
        200,
    )
