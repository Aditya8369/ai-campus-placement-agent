import re
from flask import Blueprint, Response, jsonify, render_template, request

from utils.hackathon_deck_engine import (
    PITCH_DURATION_PRESETS,
    HackathonDeckError,
    generate_six_slide_hackathon_deck,
)

hackathon_deck_bp = Blueprint("hackathon_deck", __name__)


@hackathon_deck_bp.route("/hackathon-deck", methods=["GET"])
def hackathon_deck_page():
    return render_template(
        "hackathon_deck.html",
        presets=PITCH_DURATION_PRESETS,
    )


@hackathon_deck_bp.route("/api/hackathon-deck/generate", methods=["POST"])
def api_generate_hackathon_deck():
    payload = request.get_json(silent=True) or {}
    try:
        deck = generate_six_slide_hackathon_deck(payload)
        return jsonify({"success": True, "deck": deck}), 200
    except HackathonDeckError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@hackathon_deck_bp.route("/api/hackathon-deck/export.md", methods=["POST"])
def api_export_hackathon_deck_markdown():
    payload = request.get_json(silent=True) or {}
    try:
        deck = generate_six_slide_hackathon_deck(payload)
        slug = (
            re.sub(r"[^A-Za-z0-9_-]+", "_", deck["project_title"]).strip("_")
            or "Hackathon_Deck"
        )
        return Response(
            deck["markdown_script"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}_6Slide_Deck.md"'
            },
        )
    except HackathonDeckError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
