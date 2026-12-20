from pathlib import Path

from flask import Blueprint, jsonify, render_template, request, session as flask_session

import config
from utils.glossary_quiz_engine import (
    DEFAULT_QUIZ_LENGTH,
    GlossaryQuizError,
    generate_quick_check_quiz,
    grade_quick_check_quiz,
    search_glossary_terms,
)
from utils.response_optimizer import serve_with_conditional_cache

tech_glossary_bp = Blueprint("tech_glossary", __name__)


@tech_glossary_bp.route("/tech-glossary", methods=["GET"])
def tech_glossary_page():
    base_dir = Path(config.BASE_DIR)
    data_path = base_dir / "data" / "placement_glossary.json"
    tpl_path = base_dir / "templates" / "tech_glossary.html"

    def _build_glossary():
        directory = search_glossary_terms(category="all", search_query="")
        initial_quiz = generate_quick_check_quiz(num_questions=DEFAULT_QUIZ_LENGTH, category="all")
        return render_template(
            "tech_glossary.html",
            directory=directory,
            initial_quiz=initial_quiz,
        )

    return serve_with_conditional_cache(
        request,
        source_paths=[data_path, tpl_path],
        builder_fn=_build_glossary,
        cache_key="tech_glossary_page",
        is_user_specific=bool(flask_session.get("user_id")),
    )


@tech_glossary_bp.route("/api/glossary/terms", methods=["GET"])
def api_search_glossary_terms():
    category = request.args.get("category", "all")
    search_query = request.args.get("q", "")
    data_path = Path(config.BASE_DIR) / "data" / "placement_glossary.json"

    def _build_terms():
        try:
            result = search_glossary_terms(category=category, search_query=search_query)
            return jsonify({"success": True, **result}), 200
        except GlossaryQuizError as exc:
            return jsonify({"success": False, "message": exc.message}), exc.status_code

    return serve_with_conditional_cache(
        request,
        source_paths=[data_path],
        builder_fn=_build_terms,
        cache_key=f"api_glossary_terms:{category}:{search_query}",
        is_user_specific=False,
    )


@tech_glossary_bp.route("/api/glossary/quiz", methods=["GET"])
def api_get_glossary_quiz():
    category = request.args.get("category", "all")
    try:
        count = int(request.args.get("count", DEFAULT_QUIZ_LENGTH))
    except ValueError:
        count = DEFAULT_QUIZ_LENGTH

    try:
        quiz = generate_quick_check_quiz(num_questions=count, category=category)
        return jsonify({"success": True, **quiz}), 200
    except GlossaryQuizError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@tech_glossary_bp.route("/api/glossary/quiz/grade", methods=["POST"])
def api_grade_glossary_quiz():
    payload = request.get_json(silent=True) or {}
    submissions = payload.get("answers") or payload.get("submissions") or []
    try:
        graded = grade_quick_check_quiz(submissions=submissions)
        return jsonify({"success": True, **graded}), 200
    except GlossaryQuizError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
