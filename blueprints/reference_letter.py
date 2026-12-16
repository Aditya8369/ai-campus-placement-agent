"""
Reference Letter Request Blueprint (#1951)
==========================================
Generates tailored reference letter request drafts by recipient type
(professor, internship manager, project guide) with a deadline field,
attachment checklist, and one-click clipboard copy.
"""

from flask import Blueprint, jsonify, render_template, request

from utils.reference_letter_helper import (
    ReferenceLetterError,
    compose_reference_letter_request,
    load_reference_letter_templates,
)

reference_letter_bp = Blueprint("reference_letter", __name__)


@reference_letter_bp.route("/reference-letter", methods=["GET"])
def reference_letter_page():
    """Render the reference letter request composer & attachment checklist page."""
    dataset = load_reference_letter_templates()
    return render_template(
        "reference_letter.html",
        recipient_types=dataset.get("recipient_types", {}),
        checklist=dataset.get("attachment_checklist", []),
    )


@reference_letter_bp.route("/api/reference-letter/templates", methods=["GET"])
def api_get_reference_letter_templates():
    """Return supported recipient types and attachment checklist."""
    dataset = load_reference_letter_templates()
    return jsonify({
        "success": True,
        "recipient_types": dataset.get("recipient_types", {}),
        "attachment_checklist": dataset.get("attachment_checklist", []),
    }), 200


@reference_letter_bp.route("/api/reference-letter/compose", methods=["POST"])
def api_compose_reference_letter():
    """Generate a tailored reference letter request email draft."""
    payload = request.get_json(silent=True) or {}
    try:
        draft = compose_reference_letter_request(payload)
        return jsonify({"success": True, "draft": draft}), 200
    except ReferenceLetterError as exc:
        return jsonify({"success": False, "error": exc.message}), exc.status_code
