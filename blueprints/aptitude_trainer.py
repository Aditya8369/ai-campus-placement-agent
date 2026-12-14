from flask import Blueprint, jsonify, render_template, request

from utils.aptitude_engine import (
    DEFAULT_QUIZ_COUNT,
    AptitudeTrainerError,
    generate_timed_aptitude_quiz,
    grade_aptitude_quiz,
)

aptitude_trainer_bp = Blueprint("aptitude_trainer", __name__)


@aptitude_trainer_bp.route("/aptitude-trainer", methods=["GET"])
def aptitude_trainer_page():
    section = (request.args.get("section") or "all").strip().lower()
    quiz = generate_timed_aptitude_quiz(section_filter=section, num_questions=DEFAULT_QUIZ_COUNT)
    return render_template("aptitude_trainer.html", quiz=quiz)


@aptitude_trainer_bp.route("/api/aptitude/quiz", methods=["GET"])
def api_get_aptitude_quiz():
    section = (request.args.get("section") or "all").strip().lower()
    try:
        count = int(request.args.get("count", DEFAULT_QUIZ_COUNT))
    except ValueError:
        count = DEFAULT_QUIZ_COUNT

    try:
        quiz = generate_timed_aptitude_quiz(section_filter=section, num_questions=count)
        return jsonify({"success": True, **quiz}), 200
    except AptitudeTrainerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@aptitude_trainer_bp.route("/api/aptitude/grade", methods=["POST"])
def api_grade_aptitude_quiz():
    payload = request.get_json(silent=True) or {}
    submissions = payload.get("answers") or payload.get("submissions") or []
    total_seconds = payload.get("total_seconds_spent", 0)

    try:
        report = grade_aptitude_quiz(
            submissions=submissions,
            total_seconds_spent=total_seconds,
        )
        return jsonify({"success": True, **report}), 200
    except AptitudeTrainerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
