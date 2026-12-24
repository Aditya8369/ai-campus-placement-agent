import json
import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.eligibility_engine import (
    BORDERLINE_CGPA_WINDOW,
    SUPPORTED_BRANCHES,
    EligibilityCheckerError,
    EligibilityValidationError,
    create_company_eligibility_rule,
    delete_company_eligibility_rule,
    evaluate_company_eligibility,
    evaluate_profile_against_rules,
    export_filtered_shortlist,
    list_company_eligibility_rules,
)

eligibility_bp = Blueprint("eligibility_checker", __name__)
# Alias retained for any callers importing `eligibility_checker_bp`.
eligibility_checker_bp = eligibility_bp


def _resolve_elig_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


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


@eligibility_bp.route("/api/eligibility/rules", methods=["GET"])
def api_list_eligibility_rules():
    user_id = _resolve_elig_user_id()
    rules = list_company_eligibility_rules(user_id=user_id)
    return jsonify({"success": True, "count": len(rules), "rules": rules}), 200


@eligibility_bp.route("/api/eligibility/rules", methods=["POST"])
def api_create_eligibility_rule():
    user_id = _resolve_elig_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        rule = create_company_eligibility_rule(user_id=user_id, payload=payload)
        return jsonify({"success": True, "rule": rule}), 201
    except EligibilityCheckerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@eligibility_bp.route("/api/eligibility/rules/<rule_id>", methods=["DELETE"])
def api_delete_eligibility_rule(rule_id: str):
    user_id = _resolve_elig_user_id()
    deleted = delete_company_eligibility_rule(user_id=user_id, rule_id=rule_id)
    if not deleted:
        return jsonify({"success": False, "message": "Company rule not found."}), 404
    return jsonify({"success": True}), 200


@eligibility_bp.route("/api/eligibility/export.json", methods=["POST"])
def api_export_eligibility_json():
    user_id = _resolve_elig_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        report = evaluate_profile_against_rules(user_id=user_id, raw_profile=payload)
        json_text = json.dumps(report, indent=2, ensure_ascii=False)
        return Response(
            json_text,
            mimetype="application/json; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="campus_eligibility_report.json"'
            },
        )
    except EligibilityCheckerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
