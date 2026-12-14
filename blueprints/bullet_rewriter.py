from flask import Blueprint, Response, jsonify, render_template, request

from utils.bullet_rewriter_engine import (
    BulletRewriterError,
    analyze_resume_bullets_batch,
    load_action_verb_bank,
    render_rewritten_bullets_markdown,
)

bullet_rewriter_bp = Blueprint("bullet_rewriter", __name__)


@bullet_rewriter_bp.route("/bullet-rewriter", methods=["GET"])
def bullet_rewriter_page():
    bank = load_action_verb_bank()
    return render_template(
        "bullet_rewriter.html",
        verb_categories=bank.get("verb_categories", {}),
    )


@bullet_rewriter_bp.route("/api/bullet-rewriter/analyze", methods=["POST"])
def api_analyze_resume_bullets():
    payload = request.get_json(silent=True) or {}
    bullets_text = str(payload.get("bullets_text") or "")
    domain_focus = str(payload.get("domain_focus") or "architecture_systems")

    try:
        report = analyze_resume_bullets_batch(
            raw_bullets_text=bullets_text,
            domain_focus=domain_focus,
        )
        return jsonify({"success": True, **report}), 200
    except BulletRewriterError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@bullet_rewriter_bp.route("/api/bullet-rewriter/export.md", methods=["POST"])
def api_export_rewritten_bullets_markdown():
    payload = request.get_json(silent=True) or {}
    bullets_text = str(payload.get("bullets_text") or "")
    domain_focus = str(payload.get("domain_focus") or "architecture_systems")

    try:
        report = analyze_resume_bullets_batch(
            raw_bullets_text=bullets_text,
            domain_focus=domain_focus,
        )
        md_content = render_rewritten_bullets_markdown(report)
        return Response(
            md_content,
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="polished_resume_bullets.md"'
            },
        )
    except BulletRewriterError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
