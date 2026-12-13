import io
import json

from flask import Blueprint, jsonify, render_template, request, send_file, session

from routes.common import _is_student_authorized
from utils.database import get_analysis
from utils.skill_confidence import build_skill_plan, validate_ratings

skill_confidence_bp = Blueprint("skill_confidence", __name__)
SESSION_RATINGS_KEY = "skill_confidence_ratings"


def _load_analysis(analysis_id):
    if not analysis_id:
        return None
    analysis = get_analysis(analysis_id)
    if not analysis or not _is_student_authorized(analysis):
        return None
    return analysis


def _ratings():
    stored = session.get(SESSION_RATINGS_KEY, {})
    return stored if isinstance(stored, dict) else {}


@skill_confidence_bp.get("/skill-confidence")
def skill_confidence_page():
    analysis_id = request.args.get("analysis_id", "")
    analysis = _load_analysis(analysis_id)
    if not analysis:
        return "Placement analysis not found or access denied.", 404
    results = analysis.get("results") or analysis.get("result") or {}
    target_role = analysis.get("target_role") or results.get("target_role") or "Target role"
    plan = build_skill_plan(results, target_role, _ratings())
    return render_template("skill_confidence.html", plan=plan, analysis_id=analysis_id, target_role=target_role)


@skill_confidence_bp.post("/api/skill-confidence/rating")
def update_skill_confidence():
    payload = request.get_json(silent=True) or {}
    analysis = _load_analysis(payload.get("analysis_id"))
    if not analysis:
        return jsonify({"success": False, "message": "Placement analysis not found or access denied."}), 404
    try:
        ratings = validate_ratings({payload.get("skill", ""): payload.get("rating")})
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    stored = _ratings()
    stored.update(ratings)
    session[SESSION_RATINGS_KEY] = stored
    return jsonify({"success": True, "ratings": stored})


@skill_confidence_bp.post("/api/skill-confidence/import")
def import_skill_confidence():
    payload = request.get_json(silent=True) or {}
    if not _load_analysis(payload.get("analysis_id")):
        return jsonify({"success": False, "message": "Placement analysis not found or access denied."}), 404
    data = payload.get("data")
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return jsonify({"success": False, "message": "This is not a supported skill confidence export file."}), 400
    try:
        ratings = validate_ratings(data.get("ratings"))
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    session[SESSION_RATINGS_KEY] = {**_ratings(), **ratings}
    return jsonify({"success": True, "imported": len(ratings)})


@skill_confidence_bp.get("/api/skill-confidence/export")
def export_skill_confidence():
    analysis_id = request.args.get("analysis_id", "")
    analysis = _load_analysis(analysis_id)
    if not analysis:
        return jsonify({"success": False, "message": "Placement analysis not found or access denied."}), 404
    results = analysis.get("results") or analysis.get("result") or {}
    export_data = {
        "schema_version": 1,
        "target_role": analysis.get("target_role") or results.get("target_role") or "Target role",
        "ratings": _ratings(),
    }
    content = json.dumps(export_data, ensure_ascii=False, indent=2)
    return send_file(io.BytesIO(content.encode("utf-8")), mimetype="application/json", as_attachment=True, download_name="skill-confidence-ratings.json")
