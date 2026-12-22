"""
Funding & Mentorship Programmes Directory Blueprint (#2373)
===========================================================
Serves curated scholarships, fellowships, grants, and mentorship programmes with
combined filters (year, gender focus, branch, deadline, expired toggle), persistent
per-student bookmarks, and one-click deadline tracking.
"""

from __future__ import annotations

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from utils.funding_mentorship_service import (
    add_programme_deadline_to_tracker,
    filter_programmes,
    toggle_programme_bookmark,
)

funding_mentorship_bp = Blueprint("funding_mentorship", __name__)


def _resolve_student_id() -> str:
    uid = (
        flask_session.get("user_id")
        or getattr(g, "user_id", None)
        or flask_session.get("student_id")
    )
    if uid and str(uid).strip():
        return str(uid).strip()
    return "default_student"


@funding_mentorship_bp.route("/funding-programmes", methods=["GET"])
def funding_programmes_page():
    """Render the Scholarships, Fellowships & Mentorship Programmes Directory."""
    student_id = _resolve_student_id()
    year = request.args.get("year") or "all"
    gender_focus = request.args.get("gender_focus") or "all"
    branch = request.args.get("branch") or "all"
    deadline_window = request.args.get("deadline_window") or "all"
    include_expired = (request.args.get("include_expired") or "false").lower() == "true"
    bookmarked_only = (request.args.get("bookmarked_only") or "false").lower() == "true"
    search_q = request.args.get("q") or ""

    try:
        directory = filter_programmes(
            student_id=student_id,
            year=year,
            gender_focus=gender_focus,
            branch=branch,
            deadline_window=deadline_window,
            include_expired=include_expired,
            bookmarked_only=bookmarked_only,
            search=search_q,
        )
    except ValueError:
        directory = filter_programmes(student_id=student_id)

    return render_template("funding_mentorship.html", directory=directory)


@funding_mentorship_bp.route("/api/funding-programmes", methods=["GET"])
def api_funding_programmes_list():
    """Return filtered directory entries JSON (expired hidden by default)."""
    student_id = _resolve_student_id()
    try:
        directory = filter_programmes(
            student_id=student_id,
            year=request.args.get("year"),
            gender_focus=request.args.get("gender_focus"),
            branch=request.args.get("branch"),
            deadline_window=request.args.get("deadline_window"),
            include_expired=(request.args.get("include_expired") or "false").lower() == "true",
            bookmarked_only=(request.args.get("bookmarked_only") or "false").lower() == "true",
            search=request.args.get("q"),
        )
        return jsonify({"success": True, **directory}), 200
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@funding_mentorship_bp.route("/api/funding-programmes/<programme_id>/bookmark", methods=["POST"])
def api_toggle_funding_bookmark(programme_id: str):
    """Toggle persistent bookmark status for a programme."""
    student_id = _resolve_student_id()
    try:
        res = toggle_programme_bookmark(student_id, programme_id)
        return jsonify({"success": True, **res}), 200
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 404


@funding_mentorship_bp.route("/api/funding-programmes/<programme_id>/add-to-tracker", methods=["POST"])
def api_add_funding_deadline_to_tracker(programme_id: str):
    """Add programme name, official link, and deadline into application tracker."""
    student_id = _resolve_student_id()
    try:
        res = add_programme_deadline_to_tracker(student_id, programme_id)
        return jsonify({"success": True, **res}), 200
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 404
