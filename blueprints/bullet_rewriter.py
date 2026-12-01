from flask import Blueprint, jsonify, render_template, request

from utils.bullet_rewriter_engine import (
    DOMAIN_PROFILES,
    BulletRewriterError,
    rewrite_resume_bullets,
)

bullet_rewriter_bp = Blueprint("bullet_rewriter", __name__)


@bullet_rewriter_bp.route("/bullet-rewriter", methods=["GET"])
def bullet_rewriter_page():
    return render_template("bullet_rewriter.html", domains=DOMAIN_PROFILES)


@bullet_rewriter_bp.route("/api/bullets/rewrite", methods=["POST"])
def api_rewrite_bullets():
    payload = request.get_json(silent=True) or request.form.to_dict()
    raw_bullets = payload.get("bullets") or payload.get("raw_bullets") or ""
    domain = payload.get("domain") or "general_sde"

    try:
        output = rewrite_resume_bullets(raw_bullets=raw_bullets, domain=domain)
        return jsonify({"success": True, **output}), 200
    except BulletRewriterError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code