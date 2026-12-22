"""
Company Culture Fit Questionnaire Blueprint (#2387)
===================================================
Serves a short questionnaire covering work hours, learning, remote flexibility,
and stability; ranks curated companies with visible explanations, sources, and
last-reviewed dates; supports weight adjustment and retakes without any AI call.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request, session as flask_session

from utils.company_culture_fit_service import (
    CompanyCultureFitError,
    evaluate_culture_fit,
    get_default_questionnaire_state,
    load_company_culture_data,
)

company_culture_fit_bp = Blueprint("company_culture_fit", __name__)

_SESSION_STATE_KEY = "company_culture_fit_state"


@company_culture_fit_bp.route("/company-culture-fit", methods=["GET"])
def company_culture_fit_page():
    """Render the Company Culture Fit questionnaire & ranked companies view."""
    dataset = load_company_culture_data()
    saved_state = flask_session.get(_SESSION_STATE_KEY)
    state = (
        saved_state
        if isinstance(saved_state, dict)
        else get_default_questionnaire_state()
    )

    result = evaluate_culture_fit(
        answers=state.get("answers"),
        weights=state.get("weights"),
        category=str(state.get("category") or "all"),
        data=dataset,
    )

    return render_template(
        "company_culture_fit.html",
        dataset=dataset,
        result=result,
    )


@company_culture_fit_bp.route("/api/company-culture-fit/guide", methods=["GET"])
def api_company_culture_guide():
    """Return curated culture dimensions, company notes/sources, and default weights."""
    try:
        dataset = load_company_culture_data()
    except CompanyCultureFitError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    return jsonify(
        {
            "success": True,
            "deterministic": True,
            "ai_used": False,
            "title": dataset["title"],
            "last_reviewed": dataset["last_reviewed"],
            "methodology_note": dataset.get("methodology_note", ""),
            "dimensions": dataset["dimensions"],
            "companies": dataset["companies"],
            "defaults": get_default_questionnaire_state(),
        }
    ), 200


@company_culture_fit_bp.route("/api/company-culture-fit/evaluate", methods=["POST"])
def api_evaluate_company_culture_fit():
    """Evaluate questionnaire answers and priority weights, returning ranked fits."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = {}

    try:
        result = evaluate_culture_fit(
            answers=payload.get("answers"),
            weights=payload.get("weights"),
            category=str(payload.get("category") or "all"),
        )
    except CompanyCultureFitError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    flask_session[_SESSION_STATE_KEY] = {
        "answers": result["answers"],
        "weights": result["weights"],
        "category": result["category"],
    }

    return jsonify({"success": True, **result}), 200


@company_culture_fit_bp.route("/api/company-culture-fit/reset", methods=["POST"])
def api_reset_company_culture_fit():
    """Reset questionnaire answers and weights so the student can cleanly retake."""
    defaults = get_default_questionnaire_state()
    flask_session[_SESSION_STATE_KEY] = defaults
    result = evaluate_culture_fit(
        answers=defaults["answers"],
        weights=defaults["weights"],
        category=defaults["category"],
    )
    return jsonify({"success": True, "reset": True, **result}), 200
