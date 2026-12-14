import tempfile
from pathlib import Path

import pytest
from flask import Flask

from blueprints.dsa_tracker import dsa_tracker_bp
from config import Config
from utils.dsa_readiness import (
    DSATrackerError,
    compute_company_oa_readiness,
    upsert_topic_progress,
)


@pytest.fixture
def isolated_dsa_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_dsa_tracker.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_dsa_app(isolated_dsa_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-dsa-secret"
    test_app.register_blueprint(dsa_tracker_bp)
    return test_app


def test_company_weighted_readiness_varies_by_company_weights(isolated_dsa_db):
    user_id = "user-dsa-1"

    # Solve 100% of Arrays/Hashing & Two Pointers, but 0 Dynamic Programming & Graphs:
    # - TCS weights Arrays/Hashing (30%) + Two Pointers (18%) heavily -> higher readiness
    # - Google weights Graphs (20%) + DP (18%) heavily -> lower readiness & flagged priority gaps
    upsert_topic_progress(
        user_id=user_id,
        topic_id="arrays_hashing",
        easy_solved=15,
        medium_solved=15,
        hard_solved=4,
        db_path=isolated_dsa_db,
    )
    upsert_topic_progress(
        user_id=user_id,
        topic_id="two_pointers_sliding_window",
        easy_solved=8,
        medium_solved=12,
        hard_solved=3,
        db_path=isolated_dsa_db,
    )

    tcs_report = compute_company_oa_readiness(
        user_id=user_id,
        company_name="TCS",
        db_path=isolated_dsa_db,
    )
    google_report = compute_company_oa_readiness(
        user_id=user_id,
        company_name="Google",
        db_path=isolated_dsa_db,
    )

    assert tcs_report["overall_readiness_pct"] == 48.0
    assert google_report["overall_readiness_pct"] == 22.0
    assert tcs_report["overall_readiness_pct"] > google_report["overall_readiness_pct"]

    google_gap_ids = [
        g["topic_id"] for g in google_report["under_practiced_high_weight_topics"]
    ]
    assert "graphs_shortest_path" in google_gap_ids
    assert "dynamic_programming" in google_gap_ids


def test_negative_or_unknown_topic_inputs_rejected(isolated_dsa_db):
    with pytest.raises(DSATrackerError, match="cannot be negative"):
        upsert_topic_progress(
            user_id="user-val",
            topic_id="arrays_hashing",
            easy_solved=-2,
            medium_solved=5,
            hard_solved=0,
            db_path=isolated_dsa_db,
        )

    with pytest.raises(DSATrackerError, match="Unknown DSA topic"):
        upsert_topic_progress(
            user_id="user-val",
            topic_id="quantum_sorting",
            easy_solved=1,
            medium_solved=1,
            hard_solved=1,
            db_path=isolated_dsa_db,
        )


def test_dsa_tracker_blueprint_routes(standalone_dsa_app):
    client = standalone_dsa_app.test_client()

    page = client.get("/dsa-tracker?company=Amazon")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Coding Assessment & DSA Topic Readiness Tracker" in html
    assert "Company-Weighted OA Readiness" in html

    save_resp = client.post(
        "/api/dsa/progress",
        json={
            "company": "Amazon",
            "topic_id": "trees_bst",
            "easy_solved": 10,
            "medium_solved": 12,
            "hard_solved": 3,
        },
    )
    assert save_resp.status_code == 200
    body = save_resp.get_json()
    assert body["success"] is True
    assert body["company"] == "Amazon"
    assert body["overall_readiness_pct"] == 16.0

    export_resp = client.get("/api/dsa/export?company=Amazon")
    assert export_resp.status_code == 200
    assert export_resp.get_json()["company"] == "Amazon"
