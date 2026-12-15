from flask import Blueprint, jsonify, render_template, request

from utils.portfolio_audit_engine import (
    PortfolioAuditError,
    run_portfolio_readiness_audit,
)

portfolio_audit_bp = Blueprint("portfolio_audit", __name__)


@portfolio_audit_bp.route("/portfolio-audit", methods=["GET"])
def portfolio_audit_page():
    return render_template("portfolio_audit.html")


@portfolio_audit_bp.route("/api/portfolio/audit", methods=["POST"])
def api_run_portfolio_audit():
    payload = request.get_json(silent=True) or request.form.to_dict()
    resume_text = payload.get("resume_text") or ""
    project_descriptions = payload.get("project_descriptions") or ""

    try:
        report = run_portfolio_readiness_audit(
            resume_text=resume_text,
            project_descriptions=project_descriptions,
        )
        return jsonify({"success": True, **report}), 200
    except PortfolioAuditError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
