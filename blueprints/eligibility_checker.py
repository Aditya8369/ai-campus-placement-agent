from flask import Blueprint, Response, jsonify, render_template, request

from utils.eligibility_engine import (
    BORDERLINE_CGPA_WINDOW,
    SUPPORTED_BRANCHES,
    EligibilityValidationError,
    evaluate_company_eligibility,
    export_filtered_shortlist,
)

eligibility_bp = Blueprint("eligibility_checker", __name__)


@eligibility_bp.route("/eligibility-checker", methods=["GET"])
def eligibility_checker_page():
    return render_template(
        "eligibility_checker.html",
        branches=SUPPORTED_BRANCHES,
        borderline_margin=BORDERLINE_CGPA_WINDOW,
    )


@eligibility_bp.route("/api/eligibility/evaluate", methods=["POST"])
def api_evaluate_eligibility():
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        evaluation = evaluate_company_eligibility(payload)
        return jsonify({"success": True, **evaluation}), 200
    except EligibilityValidationError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@eligibility_bp.route("/api/eligibility/export", methods=["POST"])
def api_export_eligibility_shortlist():
    payload = request.get_json(silent=True) or request.form.to_dict()
    status_filter = str(payload.get("filter") or "all")
    export_format = str(payload.get("format") or "json")

    try:
        evaluation = evaluate_company_eligibility(payload)
        content, mimetype, filename = export_filtered_shortlist(
            evaluation=evaluation,
            status_filter=status_filter,
            export_format=export_format,
        )
        return Response(
            content,
            mimetype=mimetype,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
            },
        )
    except EligibilityValidationError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
