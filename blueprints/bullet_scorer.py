from flask import Blueprint, Response, jsonify, render_template, request

from utils.bullet_impact_engine import (
    STRONG_ACTION_VERBS,
    BulletImpactError,
    evaluate_resume_bullets,
)

bullet_scorer_bp = Blueprint("bullet_scorer", __name__)


@bullet_scorer_bp.route("/bullet-scorer", methods=["GET"])
def bullet_scorer_page():
    return render_template("bullet_scorer.html", verb_groups=STRONG_ACTION_VERBS)


@bullet_scorer_bp.route("/api/bullet-scorer/evaluate", methods=["POST"])
def api_evaluate_resume_bullets():
    payload = request.get_json(silent=True) or {}
    try:
        report = evaluate_resume_bullets(payload)
        return jsonify({"success": True, "report": report}), 200
    except BulletImpactError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@bullet_scorer_bp.route("/api/bullet-scorer/export.md", methods=["POST"])
def api_export_bullet_audit_markdown():
    payload = request.get_json(silent=True) or {}
    try:
        report = evaluate_resume_bullets(payload)
        return Response(
            report["markdown_export"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="Resume_Bullet_XYZ_Audit.md"'
            },
        )
    except BulletImpactError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code