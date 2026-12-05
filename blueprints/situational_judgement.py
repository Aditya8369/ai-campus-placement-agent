from flask import Blueprint, jsonify, render_template, request

from utils.situational_judgement import SituationalQuizError, build_quiz, grade_quiz

situational_judgement_bp = Blueprint("situational_judgement", __name__)


@situational_judgement_bp.get("/situational-judgement")
def quiz_page():
    return render_template("situational_judgement.html", quiz=build_quiz())


@situational_judgement_bp.get("/api/situational-judgement/quiz")
def quiz_api():
    return jsonify({"success": True, **build_quiz()})


@situational_judgement_bp.post("/api/situational-judgement/grade")
def grade_api():
    payload = request.get_json(silent=True) or {}
    try:
        return jsonify({"success": True, **grade_quiz(payload.get("answers", []))})
    except SituationalQuizError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
