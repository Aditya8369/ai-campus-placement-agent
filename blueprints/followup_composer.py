from flask import Blueprint, jsonify, render_template, request

from utils.followup_composer_engine import (
    FollowupComposerError,
    compose_followup_email,
    load_followup_templates,
)

followup_composer_bp = Blueprint("followup_composer", __name__)


@followup_composer_bp.route("/followup-composer", methods=["GET"])
def followup_composer_page():
    dataset = load_followup_templates()
    return render_template(
        "followup_composer.html",
        scenarios=dataset.get("scenarios", {}),
        tones=dataset.get("tones", {}),
    )


@followup_composer_bp.route("/api/followup-composer/templates", methods=["GET"])
def api_get_followup_templates():
    dataset = load_followup_templates()
    return (
        jsonify(
            {
                "success": True,
                "scenarios": dataset.get("scenarios", {}),
                "tones": dataset.get("tones", {}),
            }
        ),
        200,
    )


@followup_composer_bp.route("/api/followup-composer/compose", methods=["POST"])
def api_compose_followup_email():
    payload = request.get_json(silent=True) or {}
    try:
        email_data = compose_followup_email(payload)
        return jsonify({"success": True, "email": email_data}), 200
    except FollowupComposerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
