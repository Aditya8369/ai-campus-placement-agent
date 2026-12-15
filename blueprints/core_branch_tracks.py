"""
Core Engineering Branch Tracks Blueprint (#1953)
=================================================
Serves branch-specific skills, role profiles, sample interview questions,
core-company recruitment steps, and branch-targeted skill-gap / roadmap
generation from `data/core_branch_tracks.json`.
"""

from flask import Blueprint, jsonify, render_template, request, session as flask_session

from utils.core_branch_tracks import (
    CoreBranchTrackError,
    build_branch_track_roadmap,
    evaluate_branch_track_skill_gap,
    get_branch_track_by_id,
    load_core_branch_tracks,
)

core_branch_tracks_bp = Blueprint("core_branch_tracks", __name__)


@core_branch_tracks_bp.route("/core-branch-tracks", methods=["GET"])
def core_branch_tracks_page():
    """Render the interactive core engineering branch tracks explorer & roadmap builder."""
    catalog = load_core_branch_tracks()
    tracks = catalog.get("tracks", [])
    requested_id = (
        request.args.get("track")
        or request.args.get("branch")
        or flask_session.get("active_core_branch_track")
        or (tracks[0]["id"] if tracks else "")
    )
    active_track = get_branch_track_by_id(requested_id) or (tracks[0] if tracks else None)
    return render_template(
        "core_branch_tracks.html",
        catalog=catalog,
        tracks=tracks,
        active_track=active_track,
    )


@core_branch_tracks_bp.route("/api/core-branch-tracks", methods=["GET"])
def api_list_core_branch_tracks():
    """Return the full catalog of curated core engineering branch tracks."""
    catalog = load_core_branch_tracks()
    return jsonify({
        "success": True,
        "version": catalog.get("version"),
        "last_reviewed": catalog.get("last_reviewed"),
        "tracks": catalog.get("tracks", []),
        "selected_track_id": flask_session.get("active_core_branch_track"),
    }), 200


@core_branch_tracks_bp.route("/api/core-branch-tracks/<track_id>", methods=["GET"])
def api_get_core_branch_track(track_id: str):
    """Return a single core engineering branch track profile."""
    track = get_branch_track_by_id(track_id)
    if track is None:
        return jsonify({"success": False, "error": f"Unknown core branch track '{track_id}'."}), 404
    return jsonify({"success": True, "track": track}), 200


@core_branch_tracks_bp.route("/api/core-branch-tracks/select", methods=["POST"])
def api_select_core_branch_track():
    """Save or clear the student's active branch track preference in the session."""
    payload = request.get_json(silent=True) or {}
    raw_id = str(payload.get("track_id") or "").strip()
    if not raw_id:
        flask_session.pop("active_core_branch_track", None)
        return jsonify({"success": True, "selected_track_id": None}), 200

    track = get_branch_track_by_id(raw_id)
    if track is None:
        return jsonify({"success": False, "error": f"Unknown core branch track '{raw_id}'."}), 404

    flask_session["active_core_branch_track"] = track["id"]
    return jsonify({"success": True, "selected_track_id": track["id"], "track": track}), 200


@core_branch_tracks_bp.route("/api/core-branch-tracks/skill-gap", methods=["POST"])
def api_core_branch_track_skill_gap():
    """Compute branch-specific skill gaps from provided skills or resume text."""
    payload = request.get_json(silent=True) or {}
    track_id = str(payload.get("track_id") or "").strip()
    if not track_id:
        return jsonify({"success": False, "error": "track_id is required."}), 400

    candidate_input = payload.get("skills")
    if candidate_input is None:
        candidate_input = payload.get("resume_text") or ""

    try:
        gap = evaluate_branch_track_skill_gap(
            candidate_skills=candidate_input,
            track_id=track_id,
        )
        return jsonify({"success": True, **gap}), 200
    except CoreBranchTrackError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code


@core_branch_tracks_bp.route("/api/core-branch-tracks/roadmap", methods=["POST"])
def api_core_branch_track_roadmap():
    """Compute branch skill gaps and a tailored weekly preparation roadmap."""
    payload = request.get_json(silent=True) or {}
    track_id = str(payload.get("track_id") or "").strip()
    if not track_id:
        return jsonify({"success": False, "error": "track_id is required."}), 400

    candidate_input = payload.get("skills")
    if candidate_input is None:
        candidate_input = payload.get("resume_text") or ""

    try:
        weeks = int(payload.get("weeks", 6))
    except (ValueError, TypeError):
        weeks = 6
    try:
        hours_per_week = int(payload.get("hours_per_week", 10))
    except (ValueError, TypeError):
        hours_per_week = 10

    role_name = payload.get("role_name")
    simple_english = bool(flask_session.get("simple_english_feedback", False))

    try:
        result = build_branch_track_roadmap(
            candidate_skills=candidate_input,
            track_id=track_id,
            weeks=weeks,
            hours_per_week=hours_per_week,
            role_name=role_name,
            simple_english=simple_english,
        )
        flask_session["active_core_branch_track"] = result["track_id"]
        return jsonify({"success": True, **result}), 200
    except CoreBranchTrackError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code
