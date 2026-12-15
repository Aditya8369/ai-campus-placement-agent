import pytest
from flask import Flask

from blueprints.http_api_drill import http_api_drill_bp
from utils.http_api_engine import (
    HttpApiDrillError,
    get_http_api_drill_scenarios,
    grade_http_api_drill,
)


@pytest.fixture
def standalone_http_drill_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(http_api_drill_bp)
    return test_app


def test_scenarios_strip_answer_keys_and_filter_by_category():
    all_drill = get_http_api_drill_scenarios(category="all")
    assert all_drill["scenario_count"] >= 8

    for sc in all_drill["scenarios"]:
        assert "correct_index" not in sc
        assert "explanation" not in sc
        assert len(sc["options"]) == 4

    idemp_drill = get_http_api_drill_scenarios(category="methods_idempotency")
    assert idemp_drill["scenario_count"] == 2
    assert all(sc["category"] == "methods_idempotency" for sc in idemp_drill["scenarios"])


def test_grades_http_scenarios_with_rfc_grounded_explanations():
    # http-01 -> correct_index=1 (403 Forbidden)
    # http-02 -> correct_index=1 (Idempotency-Key / PUT)
    # http-05 -> wrong index 2 (instead of 0 -> 429 Too Many Requests)
    report = grade_http_api_drill(
        submissions=[
            {"scenario_id": "http-01", "selected_index": 1},
            {"scenario_id": "http-02", "selected_index": 1},
            {"scenario_id": "http-05", "selected_index": 2},
        ]
    )

    assert report["score"] == 2
    assert report["total"] == 3
    assert report["accuracy_pct"] == 66.7
    assert "RFC 9110" in report["results"][0]["rfc_reference"]
    assert report["results"][0]["is_correct"] is True
    assert report["results"][2]["is_correct"] is False
    assert "429 Too Many Requests" in report["results"][2]["correct_text"]


def test_validation_guards_reject_invalid_category_or_empty_answers():
    with pytest.raises(HttpApiDrillError, match="Unsupported HTTP drill category"):
        get_http_api_drill_scenarios(category="ftp_gopher")

    with pytest.raises(HttpApiDrillError, match="answer at least one HTTP/REST scenario"):
        grade_http_api_drill(submissions=[])


def test_http_api_drill_blueprint_routes(standalone_http_drill_app):
    client = standalone_http_drill_app.test_client()

    page = client.get("/http-api-drill")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "REST API & HTTP Status Code Interview Drill" in html
    assert "Valid JWT Token, Insufficient Role Permissions" in html

    sc_resp = client.get("/api/http-drill/scenarios?category=caching_headers")
    assert sc_resp.status_code == 200
    assert sc_resp.get_json()["scenario_count"] == 1

    grade_resp = client.post(
        "/api/http-drill/grade",
        json={
            "answers": [
                {"scenario_id": "http-07", "selected_index": 1},
                {"scenario_id": "http-08", "selected_index": 1},
            ]
        },
    )
    assert grade_resp.status_code == 200
    body = grade_resp.get_json()
    assert body["success"] is True
    assert body["score"] == 2
    assert "RFC 9111" in body["results"][0]["rfc_reference"]
