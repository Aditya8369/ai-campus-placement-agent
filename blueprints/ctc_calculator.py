from flask import Blueprint, Response, jsonify, render_template, request

from utils.ctc_breakdown_engine import (
    CAMPUS_CTC_PRESETS,
    CtcBreakdownError,
    calculate_indian_ctc_breakdown,
)

ctc_calculator_bp = Blueprint("ctc_calculator", __name__)


@ctc_calculator_bp.route("/ctc-calculator", methods=["GET"])
def ctc_calculator_page():
    return render_template("ctc_calculator.html", presets=CAMPUS_CTC_PRESETS)


@ctc_calculator_bp.route("/api/ctc/calculate", methods=["POST"])
def api_calculate_ctc_breakdown():
    payload = request.get_json(silent=True) or {}
    try:
        report = calculate_indian_ctc_breakdown(payload)
        return jsonify({"success": True, "report": report}), 200
    except CtcBreakdownError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@ctc_calculator_bp.route("/api/ctc/export.csv", methods=["POST"])
def api_export_ctc_breakdown_csv():
    payload = request.get_json(silent=True) or {}
    try:
        report = calculate_indian_ctc_breakdown(payload)
        ctc_tag = str(report["inputs"]["ctc_lpa"]).replace(".", "_")
        return Response(
            report["csv_export"],
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="CTC_InHand_Breakdown_{ctc_tag}_LPA.csv"'
            },
        )
    except CTCCalculatorError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
