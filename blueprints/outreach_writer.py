from flask import Blueprint, jsonify, render_template, request

from utils.outreach_writer_engine import (
    OutreachWriterError,
    compose_outreach_message,
    load_outreach_templates,
)

outreach_writer_bp = Blueprint("outreach_writer", __name__)


@outreach_writer_bp.route("/outreach-writer", methods=["GET"])
def outreach_writer_page():
    dataset = load_outreach_templates()
    return render_template(
        "outreach_writer.html",
        channels=dataset.get("channels", {}),
    )


@outreach_writer_bp.route("/api/outreach-writer/templates", methods=["GET"])
def api_get_outreach_templates():
    dataset = load_outreach_templates()
    return jsonify({"success": True, "channels": dataset.get("channels", {})}), 200


@outreach_writer_bp.route("/api/outreach-writer/compose", methods=["POST"])
def api_compose_outreach_message():
    payload = request.get_json(silent=True) or {}
    try:
        composed = compose_outreach_message(payload)
        return jsonify({"success": True, "message_data": composed}), 200
    except OutreachWriterError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
