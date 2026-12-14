import pytest
from flask import Flask

from blueprints.dsa_patterns import dsa_patterns_bp
from utils.dsa_pattern_engine import (
    DSAPatternError,
    generate_cue_identification_drill,
    grade_cue_identification_drill,
    lookup_complexity_for_constraint,
    search_dsa_patterns,
)


@pytest.fixture
def standalone_dsa_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(dsa_patterns_bp)
    return test_app


def test_constraint_to_complexity_lookup_maps_10_pow_5_to_n_log_n():
    res_100k = lookup_complexity_for_constraint(100000)
    assert res_100k["matched_bucket"]["id"] == "n_100000"
    assert "O(N log N)" in res_100k["matched_bucket"]["target_complexity"]

    res_20 = lookup_complexity_for_constraint(20)
    assert "O(2^N)" in res_20["matched_bucket"]["target_complexity"]

    res_1b = lookup_complexity_for_constraint(1000000000)
    assert "O(log N)" in res_1b["matched_bucket"]["target_complexity"]


def test_search_patterns_and_grade_cue_identification_drill():
    catalog = search_dsa_patterns(search_query="Sliding Window")
    assert catalog["matched_count"] == 1
    assert "def longest_subarray_at_most_k" in catalog["patterns"][0]["template_code"]

    drill = generate_cue_identification_drill(num_questions=4, seed=7)
    assert drill["question_count"] == 4
    for q in drill["questions"]:
        assert len(q["options"]) == 4

    graded = grade_cue_identification_drill(
        submissions=[
            {"drill_id": "drill-01", "selected_pattern_id": "sliding_window"},
            {"drill_id": "drill-02", "selected_pattern_id": "two_pointers"},
        ]
    )
    assert graded["score"] == 1
    assert graded["total"] == 2
    assert graded["accuracy_pct"] == 50.0
    assert graded["results"][0]["is_correct"] is True
    assert graded["results"][1]["correct_pattern_id"] == "binary_search_answer"


def test_validation_rejects_invalid_n_or_unknown_drill_id():
    with pytest.raises(DSAPatternError, match="greater than 0"):
        lookup_complexity_for_constraint(0)

    with pytest.raises(DSAPatternError, match="Unknown drill scenario ID"):
        grade_cue_identification_drill([{"drill_id": "invalid-99", "selected_pattern_id": "sliding_window"}])


def test_dsa_patterns_blueprint_routes(standalone_dsa_app):
    client = standalone_dsa_app.test_client()

    page = client.get("/dsa-patterns")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "DSA Pattern Recognition & Complexity Cheat-Sheet Trainer" in html
    assert "O(N log N) or O(N)" in html

    lookup_resp = client.post("/api/dsa-patterns/complexity-lookup", json={"n": 100000})
    assert lookup_resp.status_code == 200
    assert "O(N log N)" in lookup_resp.get_json()["matched_bucket"]["target_complexity"]

    grade_resp = client.post(
        "/api/dsa-patterns/drill/grade",
        json={"answers": [{"drill_id": "drill-03", "selected_pattern_id": "monotonic_stack"}]},
    )
    assert grade_resp.status_code == 200
    assert grade_resp.get_json()["score"] == 1
