from flask import Blueprint, Response, jsonify, render_template, request

from utils.offer_clause_auditor import (
    EDUCATIONAL_DISCLAIMER,
    OfferChecklistError,
    audit_offer_letter_clauses,
    export_offer_checklist,
    load_offer_clause_guide,
)

offer_checklist_bp = Blueprint("offer_checklist", __name__)


@offer_checklist_bp.route("/offer-checklist", methods=["GET"])
def offer_checklist_page():
    guide = load_offer_clause_guide()
    return render_template(
        "offer_checklist.html",
        disclaimer=guide.get("disclaimer", EDUCATIONAL_DISCLAIMER),
        clauses=guide.get("clauses", []),
    )


@offer_checklist_bp.route("/api/offer-checklist/audit", methods=["POST"])
def api_audit_offer_clauses():
    payload = request.get_json(silent=True) or {}
    try:
        result = audit_offer_letter_clauses(
            offer_text=payload.get("offer_text", ""),
            checked_clause_ids=payload.get("checked_clause_ids") or [],
            company_name=payload.get("company_name", ""),
        )
        return jsonify({"success": True, **result}), 200
    except OfferChecklistError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@offer_checklist_bp.route("/api/offer-checklist/export", methods=["POST"])
def api_export_offer_checklist():
    payload = request.get_json(silent=True) or {}
    export_format = str(payload.get("format") or "markdown")
    try:
        result = audit_offer_letter_clauses(
            offer_text=payload.get("offer_text", ""),
            checked_clause_ids=payload.get("checked_clause_ids") or [],
            company_name=payload.get("company_name", ""),
        )
        content, mimetype, filename = export_offer_checklist(
            audit_result=result,
            export_format=export_format,
        )
        return Response(
            content,
            mimetype=mimetype,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
            },
        )
    except OfferChecklistError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
