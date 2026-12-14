from flask import Blueprint, Response, jsonify, render_template, request

from utils.keyword_density_engine import (
    KeywordDensityError,
    analyze_resume_keyword_density,
)

keyword_density_bp = Blueprint("keyword_density", __name__)


@keyword_density_bp.route("/keyword-density", methods=["GET"])
def keyword_density_page():
    return render_template("keyword_density.html")


@keyword_density_bp.route("/api/keyword-density/analyze", methods=["POST"])
def api_analyze_keyword_density():
    payload = request.get_json(silent=True) or {}
    resume_text = str(payload.get("resume_text") or "")

    try:
        audit = analyze_resume_keyword_density(resume_text=resume_text)
        return jsonify({"success": True, "audit": audit}), 200
    except KeywordDensityError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@keyword_density_bp.route("/api/keyword-density/export.md", methods=["POST"])
def api_export_keyword_density_markdown():
    payload = request.get_json(silent=True) or {}
    resume_text = str(payload.get("resume_text") or "")

    try:
        audit = analyze_resume_keyword_density(resume_text=resume_text)
        return Response(
            audit["markdown_report"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="resume_keyword_density_audit.md"'
            },
        )
    except KeywordDensityError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
