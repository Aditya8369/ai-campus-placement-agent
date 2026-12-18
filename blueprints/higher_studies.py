"""
Blueprint for Higher Studies vs. Placement Path Comparison (#1946).
"""

from __future__ import annotations

import uuid
from typing import List
from flask import Blueprint, jsonify, render_template, request, session

from utils.higher_studies_service import (
    HigherStudiesDataError,
    compare_selected_paths,
    evaluate_goal_questionnaire,
    link_checklist_to_study_planner,
    load_higher_studies_data,
)


higher_studies_bp = Blueprint("higher_studies", __name__)


def _resolve_planner_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


def _parse_paths_arg(raw_paths: object, fallback_ids: List[str]) -> List[str]:
    if isinstance(raw_paths, list):
        items = [str(p).strip().lower() for p in raw_paths if str(p).strip()]
        return items or fallback_ids
    if isinstance(raw_paths, str) and raw_paths.strip():
        items = [p.strip().lower() for p in raw_paths.split(",") if p.strip()]
        return items or fallback_ids
    return fallback_ids


@higher_studies_bp.route("/higher-studies", methods=["GET"])
def higher_studies_page():
    """Render Placement vs. MS / MBA / GATE comparison page."""
    data = load_higher_studies_data()
    all_ids = [p["id"] for p in data["paths"]]
    raw_query = request.args.get("paths") or ""
    selected_ids = _parse_paths_arg(raw_query, ["placement", "gate"])
    overview = compare_selected_paths(selected_ids, data=data)
    all_overviews = compare_selected_paths(all_ids, data=data)

    return render_template(
        "higher_studies.html",
        dataset=data,
        all_paths=all_overviews["selected_paths"],
        overview=overview,
        selected_ids=overview["selected_ids"],
    )


@higher_studies_bp.route("/api/higher-studies/paths", methods=["GET"])
def api_higher_studies_paths():
    """Return curated exam paths, last-reviewed date, and comparison overview."""
    try:
        data = load_higher_studies_data()
    except HigherStudiesDataError as exc:
        return jsonify({"success": False, "message": str(exc)}), 500

    all_ids = [p["id"] for p in data["paths"]]
    selected_ids = _parse_paths_arg(request.args.get("paths"), all_ids)
    overview = compare_selected_paths(selected_ids, data=data)
    return jsonify(
        {
            "success": True,
            "last_reviewed": data["last_reviewed"],
            "review_note": data.get("review_note", ""),
            "questionnaire": data.get("questionnaire", []),
            "overview": overview,
        }
    ), 200


@higher_studies_bp.route("/api/higher-studies/questionnaire", methods=["POST"])
def api_higher_studies_questionnaire():
    """Evaluate goal comparison questionnaire and return recommended paths + overviews."""
    payload = request.get_json(silent=True) or {}
    answers = payload.get("answers") if isinstance(payload.get("answers"), dict) else payload

    try:
        data = load_higher_studies_data()
        evaluation = evaluate_goal_questionnaire(answers, data=data)
        overview = compare_selected_paths(evaluation["recommended_paths"], data=data)
    except HigherStudiesDataError as exc:
        return jsonify({"success": False, "message": str(exc)}), 500

    return jsonify(
        {
            "success": True,
            "evaluation": evaluation,
            "overview": overview,
        }
    ), 200


@higher_studies_bp.route("/api/higher-studies/link-planner", methods=["POST"])
def api_higher_studies_link_planner():
    """Link selected higher-studies/placement checklist items into Study Planner."""
    payload = request.get_json(silent=True) or {}
    selected_ids = _parse_paths_arg(payload.get("paths"), [])
    item_ids = payload.get("item_ids")
    if item_ids is not None and not isinstance(item_ids, list):
        item_ids = None

    if not selected_ids:
        return jsonify(
            {
                "success": False,
                "message": "Select at least one path before adding checklist items to the Study Planner.",
            }
        ), 400

    user_id = _resolve_planner_user_id()
    result = link_checklist_to_study_planner(
        user_id=user_id,
        selected_ids=selected_ids,
        item_ids=item_ids,
    )
    return jsonify({"success": True, **result}), 200
