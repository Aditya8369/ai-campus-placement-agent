"""
Degree-Based Tracks Blueprint (#2371)
=====================================
Exposes curated degree tracks (BCA, MCA, B.Sc, B.Tech/BE) with common roles,
eligibility notes, priority skills, non-engineering resume presentation notes,
and persistent per-student default track selection for roadmaps and skill gaps.
"""

from __future__ import annotations

from flask import Blueprint, g, jsonify, render_template, request, session as flask_session

from utils.degree_tracks_service import (
    clear_student_degree_track,
    compute_degree_skill_gap,
    get_degree_track,
    load_degree_tracks_catalog,
    resolve_degree_context,
    set_student_degree_track,
)

degree_tracks_bp = Blueprint("degree_tracks", __name__)


def _resolve_student_id() -> str:
    uid = (
        flask_session.get("user_id")
        or getattr(g, "user_id", None)
        or flask_session.get("student_id")
    )
    if uid and str(uid).strip():
        return str(uid).strip()
    return "default_student"


@degree_tracks_bp.route("/degree-tracks", methods=["GET"])
def degree_tracks_page():
    """Render Degree-Based Tracks (BCA, MCA, B.Sc, Engineering) explorer & selector."""
    student_id = _resolve_student_id()
    catalog = load_degree_tracks_catalog()
    tracks = catalog["tracks"]
    explicit_id = (request.args.get("degree") or "").strip() or None
    saved_track = resolve_degree_context(
        student_id,
        explicit_degree_id=None,
        session_store=flask_session,
    )
    preview_track = get_degree_track(explicit_id) if explicit_id else saved_track
    return render_template(
        "degree_tracks.html",
        catalog=catalog,
        tracks=tracks,
        saved_track=saved_track,
        preview_track=preview_track or (tracks[0] if tracks else None),
    )


@degree_tracks_bp.route("/api/degree-tracks", methods=["GET"])
def api_list_degree_tracks():
    """Return all curated degree tracks, last_reviewed date, and current selection."""
    student_id = _resolve_student_id()
    catalog = load_degree_tracks_catalog()
    active = resolve_degree_context(student_id, session_store=flask_session)
    return (
        jsonify(
            {
                "success": True,
                "last_reviewed": catalog["last_reviewed"],
                "tracks": catalog["tracks"],
                "selected_degree_id": active["id"] if active else None,
            }
        ),
        200,
    )


@degree_tracks_bp.route("/api/degree-tracks/select", methods=["POST"])
def api_select_degree_track():
    """Persist student's default degree track for roadmap and skill gap flows."""
    student_id = _resolve_student_id()
    payload = request.get_json(silent=True) or request.form.to_dict()
    degree_id = (payload.get("degree_id") or "").strip()
    try:
        saved = set_student_degree_track(student_id, degree_id)
        if saved:
            flask_session["active_degree_track"] = saved["id"]
        else:
            flask_session.pop("active_degree_track", None)
        return (
            jsonify(
                {
                    "success": True,
                    "selected_degree_id": saved["id"] if saved else None,
                    "track": saved,
                }
            ),
            200,
        )
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400


@degree_tracks_bp.route("/api/degree-tracks/clear", methods=["POST"])
def api_clear_degree_track():
    """Clear stored degree selection so default general flows apply unchanged."""
    student_id = _resolve_student_id()
    clear_student_degree_track(student_id)
    flask_session.pop("active_degree_track", None)
    return jsonify({"success": True, "selected_degree_id": None}), 200


@degree_tracks_bp.route("/api/degree-tracks/<degree_id>/skill-gap", methods=["POST"])
def api_degree_skill_gap(degree_id: str):
    """Evaluate candidate skill list against a degree track's priority skills."""
    track = get_degree_track(degree_id)
    if track is None:
        return jsonify({"success": False, "error": f"Unknown degree track '{degree_id}'."}), 404
    payload = request.get_json(silent=True) or {}
    skills = payload.get("skills")
    if isinstance(skills, str):
        skills = [s.strip() for s in skills.split(",") if s.strip()]
    elif not isinstance(skills, list):
        skills = []
    gap = compute_degree_skill_gap(skills, track)
    return jsonify({"success": True, **gap}), 200
