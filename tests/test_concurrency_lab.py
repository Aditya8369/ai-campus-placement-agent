import pytest
from flask import Flask

from blueprints.concurrency_lab import concurrency_lab_bp
from utils.concurrency_lab_engine import (
    ConcurrencyLabError,
    get_concurrency_scenarios,
    grade_concurrency_lab_submissions,
)


@pytest.fixture
def standalone_conc_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(concurrency_lab_bp)
    return test_app


def test_scenarios_strip_answers_and_filter_by_bug_category():
    all_data = get_concurrency_scenarios(category="all")
    assert all_data["scenario_count"] >= 5

    for sc in all_data["scenarios"]:
        assert "correct_index" not in sc
        assert "python_fixed" not in sc
        assert "java_fixed" not in sc
        assert "python_buggy" in sc
        assert "java_buggy" in sc

    deadlocks = get_concurrency_scenarios(category="deadlock")
    assert deadlocks["scenario_count"] == 2
    assert all(s["category"] == "deadlock" for s in deadlocks["scenarios"])


def test_grades_concurrency_scenarios_and_returns_broken_vs_thread_safe_fixes():
    report = grade_concurrency_lab_submissions(
        submissions=[
            {"scenario_id": "conc-01", "selected_index": 1},
            {"scenario_id": "conc-02", "selected_index": 1},
            {"scenario_id": "conc-03", "selected_index": 2},
        ]
    )

    assert report["score"] == 2
    assert report["total"] == 3
    assert report["accuracy_pct"] == 66.7
    assert report["results"][0]["is_correct"] is True
    assert len(report["results"][0]["step_by_step_fix"]) >= 3
    assert "self.seats -= 1" in report["results"][0]["python_buggy"]
    assert "threading.Lock" in report["results"][0]["python_fixed"]
    assert "synchronized" in report["results"][0]["java_fixed"]
    assert report["results"][2]["is_correct"] is False
    assert "Starvation" in report["results"][2]["bug_classification"]


def test_validation_guards_reject_invalid_category_or_empty_submissions():
    with pytest.raises(ConcurrencyLabError, match="Unsupported concurrency category"):
        get_concurrency_scenarios(category="quantum_locks")

    with pytest.raises(ConcurrencyLabError, match="answer at least one concurrency scenario"):
        grade_concurrency_lab_submissions(submissions=[])


def test_concurrency_lab_blueprint_routes(standalone_conc_app):
    client = standalone_conc_app.test_client()

    page = client.get("/concurrency-lab")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Concurrency, Threading & Deadlock Scenario Analyzer" in html
    assert "Broken Concurrent Code Snippet" in html

    grade_resp = client.post(
        "/api/concurrency-lab/grade",
        json={
            "answers": [
                {"scenario_id": "conc-04", "selected_index": 0},
                {"scenario_id": "conc-05", "selected_index": 0},
            ]
        },
    )
    assert grade_resp.status_code == 200
    body = grade_resp.get_json()
    assert body["success"] is True
    assert body["score"] == 2
