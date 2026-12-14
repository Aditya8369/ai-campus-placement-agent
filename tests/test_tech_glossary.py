import pytest
from flask import Flask

from blueprints.tech_glossary import tech_glossary_bp
from utils.glossary_quiz_engine import (
    GlossaryQuizError,
    generate_quick_check_quiz,
    grade_quick_check_quiz,
    search_glossary_terms,
)


@pytest.fixture
def standalone_glossary_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(tech_glossary_bp)
    return test_app


def test_search_glossary_filters_by_category_and_keyword():
    all_terms = search_glossary_terms(category="all", search_query="")
    assert all_terms["total_terms"] >= 18
    assert all_terms["matched_count"] == all_terms["total_terms"]

    hr_terms = search_glossary_terms(category="campus_hr_comp", search_query="Gratuity")
    assert hr_terms["matched_count"] == 1
    assert hr_terms["terms"][0]["acronym"] == "Gratuity"

    jwt_terms = search_glossary_terms(category="web_security", search_query="JWT")
    assert jwt_terms["matched_count"] == 1
    assert "JSON Web Token" in jwt_terms["terms"][0]["full_name"]


def test_generates_5_question_mcq_quiz_and_grades_with_explanations():
    quiz = generate_quick_check_quiz(num_questions=5, category="all", seed=42)
    assert quiz["question_count"] == 5
    assert len(quiz["questions"]) == 5

    for q in quiz["questions"]:
        assert len(q["options"]) == 4
        assert len({o["text"] for o in q["options"]}) == 4

    # Lookup canonical answer for Q1 and pass a wrong answer for Q2
    all_lookup = {
        t["id"]: t["definition"]
        for t in search_glossary_terms(category="all")["terms"]
    }
    q1 = quiz["questions"][0]
    q2 = quiz["questions"][1]

    graded = grade_quick_check_quiz(
        submissions=[
            {"term_id": q1["term_id"], "selected_text": all_lookup[q1["term_id"]]},
            {"term_id": q2["term_id"], "selected_text": "Deliberately incorrect option"},
        ]
    )

    assert graded["score"] == 1
    assert graded["total"] == 2
    assert graded["score_pct"] == 50.0
    assert graded["results"][0]["is_correct"] is True
    assert graded["results"][1]["is_correct"] is False
    assert q2["acronym"] in graded["results"][1]["explanation"]


def test_validation_rejects_invalid_category_or_empty_submission():
    with pytest.raises(GlossaryQuizError, match="Unsupported category"):
        search_glossary_terms(category="non_existent_category")

    with pytest.raises(GlossaryQuizError, match="at least one quiz question"):
        grade_quick_check_quiz(submissions=[])


def test_tech_glossary_blueprint_routes(standalone_glossary_app):
    client = standalone_glossary_app.test_client()

    page = client.get("/tech-glossary")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Technical Terminology & Acronym Glossary" in html
    assert "Instant 5-Question Quick-Check Drill" in html

    terms_resp = client.get("/api/glossary/terms?category=databases_distributed&q=ACID")
    assert terms_resp.status_code == 200
    assert terms_resp.get_json()["matched_count"] == 1

    quiz_resp = client.get("/api/glossary/quiz?count=5")
    assert quiz_resp.status_code == 200
    questions = quiz_resp.get_json()["questions"]
    assert len(questions) == 5

    grade_resp = client.post(
        "/api/glossary/quiz/grade",
        json={
            "answers": [
                {"term_id": q["term_id"], "selected_text": q["options"][0]["text"]}
                for q in questions
            ]
        },
    )
    assert grade_resp.status_code == 200
    body = grade_resp.get_json()
    assert body["success"] is True
    assert body["total"] == 5
