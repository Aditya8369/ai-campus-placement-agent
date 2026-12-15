from flask import Blueprint, Response, jsonify, render_template, request

from utils.offer_matrix_engine import (
    DEFAULT_WEIGHTS,
    WORK_MODES,
    OfferMatrixError,
    compare_job_offers,
)

offer_matrix_bp = Blueprint("offer_matrix", __name__)


@offer_matrix_bp.route("/offer-matrix", methods=["GET"])
def offer_matrix_page():
    return render_template(
        "offer_matrix.html",
        default_weights=DEFAULT_WEIGHTS,
        work_modes=WORK_MODES,
    )


@offer_matrix_bp.route("/api/offer-matrix/compare", methods=["POST"])
def api_compare_job_offers():
    payload = request.get_json(silent=True) or {}
    try:
        report = compare_job_offers(payload)
        return jsonify({"success": True, "report": report}), 200
    except OfferMatrixError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@offer_matrix_bp.route("/api/offer-matrix/export.md", methods=["POST"])
def api_export_offer_matrix_markdown():
    payload = request.get_json(silent=True) or {}
    try:
        report = compare_job_offers(payload)
        return Response(
            report["markdown_export"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="Competing_Offers_Comparison.md"'
            },
        )
    except OfferDecisionError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
