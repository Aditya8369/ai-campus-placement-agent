import pytest
from flask import Flask

from blueprints.aptitude_trainer import aptitude_trainer_bp
from utils.aptitude_engine import (
    AptitudeTrainerError,
    generate_timed_aptitude_quiz,
    grade_aptitude_quiz,
)


@pytest.fixture
def standalone_aptitude_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(aptitude_trainer_bp)
    return test_app


def test_generate_timed_aptitude_quiz_hides_answers_and_sets_time_budget():
    quiz = generate_timed_aptitude_quiz(section_filter="all", num_questions=6, seed=101)
    assert quiz["question_count"] == 6
    assert quiz["time_limit_seconds"] == 360
    assert len(quiz["questions"]) == 6

    for q in quiz["questions"]:
        assert "correct_index" not in q
        assert "explanation" not in q
        assert len(q["options"]) == 4


def test_grade_aptitude_quiz_computes_section_accuracy_pacing_and_explanations():
    # quant-01 -> correct_index=1
    # quant-02 -> correct_index=0 (we submit wrong index 2)
    # logic-01 -> correct_index=2
    # di-01    -> correct_index=1
    report = grade_aptitude_quiz(
        submissions=[
            {"question_id": "quant-01", "selected_index": 1},
            {"question_id": "quant-02", "selected_index": 2},
            {"question_id": "logic-01", "selected_index": 2},
            {"question_id": "di-01", "selected_index": 1},
        ],
        total_seconds_spent=160,
    )

    assert report["score"] == 3
    assert report["total_questions"] == 4
    assert report["overall_accuracy_pct"] == 75.0
    assert report["pacing"]["total_seconds"] == 160.0
    assert report["pacing"]["avg_seconds_per_question"] == 40.0
    assert "Fast Pace" in report["pacing"]["pacing_verdict"]

    by_sec = {s["section"]: s for s in report["section_breakdown"]}
    assert by_sec["quantitative"]["accuracy_pct"] == 50.0
    assert by_sec["logical"]["accuracy_pct"] == 100.0
    assert by_sec["data_interpretation"]["accuracy_pct"] == 100.0

    for item in report["results"]:
        assert item["explanation"]


def test_validation_rejects_invalid_section_or_empty_submissions():
    with pytest.raises(AptitudeTrainerError, match="Unsupported aptitude section"):
        generate_timed_aptitude_quiz(section_filter="verbal_poetry")

    with pytest.raises(AptitudeTrainerError, match="submit at least one quiz question"):
        grade_aptitude_quiz(submissions=[])


def test_aptitude_trainer_blueprint_routes(standalone_aptitude_app):
    client = standalone_aptitude_app.test_client()

    page = client.get("/aptitude-trainer")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Campus Aptitude & Quantitative Reasoning Mock Trainer" in html
    assert "Remaining Time" in html

    quiz_resp = client.get("/api/aptitude/quiz?section=quantitative&count=3")
    assert quiz_resp.status_code == 200
    q_data = quiz_resp.get_json()
    assert q_data["question_count"] == 3
    assert all(q["section"] == "quantitative" for q in q_data["questions"])

    grade_resp = client.post(
        "/api/aptitude/grade",
        json={
            "total_seconds_spent": 90,
            "answers": [
                {"question_id": q["id"], "selected_index": 0}
                for q in q_data["questions"]
            ],
        },
    )
    assert grade_resp.status_code == 200
    g_body = grade_resp.get_json()
    assert g_body["success"] is True
    assert g_body["pacing"]["avg_seconds_per_question"] == 30.0
