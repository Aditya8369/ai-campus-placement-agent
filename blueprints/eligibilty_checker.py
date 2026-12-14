import json
import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.eligibility_engine import (
    SUPPORTED_BRANCHES,
    EligibilityCheckerError,
    create_company_eligibility_rule,
    delete_company_eligibility_rule,
    evaluate_profile_against_rules,
    list_company_eligibility_rules,
)

eligibility_checker_bp = Blueprint("eligibility_checker", __name__)


def _resolve_elig_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@eligibility_checker_bp.route("/eligibility-checker", methods=["GET"])
def eligibility_checker_page():
    user_id = _resolve_elig_user_id()
    default_profile = {
        "student_name": "Candidate",
        "branch": "CSE",
        "cgpa": 7.85,
        "tenth_pct": 84.0,
        "twelfth_pct": 79.0,
        "active_backlogs": 0,
    }
    report = evaluate_profile_against_rules(user_id=user_id, raw_profile=default_profile)
    return render_template(
        "eligibility_checker.html",
        branches=SUPPORTED_BRANCHES,
        report=report,
    )


@eligibility_checker_bp.route("/api/eligibility/rules", methods=["GET"])
def api_list_eligibility_rules():
    user_id = _resolve_elig_user_id()
    rules = list_company_eligibility_rules(user_id=user_id)
    return jsonify({"success": True, "count": len(rules), "rules": rules}), 200


@eligibility_checker_bp.route("/api/eligibility/rules", methods=["POST"])
def api_create_eligibility_rule():
    user_id = _resolve_elig_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        rule = create_company_eligibility_rule(user_id=user_id, payload=payload)
        return jsonify({"success": True, "rule": rule}), 201
    except EligibilityCheckerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@eligibility_checker_bp.route("/api/eligibility/rules/<rule_id>", methods=["DELETE"])
def api_delete_eligibility_rule(rule_id: str):
    user_id = _resolve_elig_user_id()
    deleted = delete_company_eligibility_rule(user_id=user_id, rule_id=rule_id)
    if not deleted:
        return jsonify({"success": False, "message": "Company rule not found."}), 404
    return jsonify({"success": True}), 200


@eligibility_checker_bp.route("/api/eligibility/evaluate", methods=["POST"])
def api_evaluate_eligibility():
    user_id = _resolve_elig_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        report = evaluate_profile_against_rules(user_id=user_id, raw_profile=payload)
        return jsonify({"success": True, "report": report}), 200
    except EligibilityCheckerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@eligibility_checker_bp.route("/api/eligibility/export.json", methods=["POST"])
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
