from flask import Blueprint, Response, jsonify, render_template, request

from utils.offer_decision_engine import (
    DEFAULT_CRITERIA,
    MAX_OFFERS_ALLOWED,
    OfferDecisionError,
    evaluate_offer_matrix,
    export_offer_matrix,
)

offer_matrix_bp = Blueprint("offer_matrix", __name__)


@offer_matrix_bp.route("/offer-matrix", methods=["GET"])
def offer_matrix_page():
    return render_template(
        "offer_matrix.html",
        criteria=DEFAULT_CRITERIA,
        max_offers=MAX_OFFERS_ALLOWED,
    )


@offer_matrix_bp.route("/api/offers/evaluate", methods=["POST"])
def api_evaluate_offer_matrix():
    payload = request.get_json(silent=True) or {}
    try:
        evaluation = evaluate_offer_matrix(payload)
        return jsonify({"success": True, **evaluation}), 200
    except OfferDecisionError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@offer_matrix_bp.route("/api/offers/export", methods=["POST"])
def api_export_offer_matrix():
    payload = request.get_json(silent=True) or {}
    export_format = str(payload.get("format") or "markdown")
    try:
        evaluation = evaluate_offer_matrix(payload)
        content, mimetype, filename = export_offer_matrix(
            evaluation=evaluation,
            export_format=export_format,
        )
        return Response(
            content,
            mimetype=mimetype,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
            },
        )
    except OfferDecisionError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
