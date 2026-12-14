from flask import Blueprint, Response, jsonify, render_template, request

from utils.offer_auditor_engine import (
    NON_LEGAL_EDUCATIONAL_DISCLAIMER,
    OfferAuditorError,
    audit_offer_letter_clauses,
    load_offer_clause_rules,
)

offer_auditor_bp = Blueprint("offer_auditor", __name__)


@offer_auditor_bp.route("/offer-auditor", methods=["GET"])
def offer_auditor_page():
    rules = load_offer_clause_rules()
    return render_template(
        "offer_auditor.html",
        disclaimer=NON_LEGAL_EDUCATIONAL_DISCLAIMER,
        rules_count=len(rules),
    )


@offer_auditor_bp.route("/api/offer-auditor/rules", methods=["GET"])
def api_get_offer_clause_rules():
    rules = load_offer_clause_rules()
    return jsonify({"success": True, "count": len(rules), "rules": rules}), 200


@offer_auditor_bp.route("/api/offer-auditor/audit", methods=["POST"])
def api_audit_offer_letter():
    payload = request.get_json(silent=True) or {}
    offer_text = str(payload.get("offer_text") or "")

    try:
        audit = audit_offer_letter_clauses(offer_text=offer_text)
        return jsonify({"success": True, "audit": audit}), 200
    except OfferAuditorError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@offer_auditor_bp.route("/api/offer-auditor/export.md", methods=["POST"])
def api_export_offer_audit_markdown():
    payload = request.get_json(silent=True) or {}
    offer_text = str(payload.get("offer_text") or "")

    try:
        audit = audit_offer_letter_clauses(offer_text=offer_text)
        return Response(
            audit["markdown_report"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="offer_letter_clause_audit.md"'
            },
        )
    except OfferAuditorError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
