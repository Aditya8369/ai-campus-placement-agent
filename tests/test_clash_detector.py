from datetime import date

import pytest
from flask import Flask

from blueprints.clash_detector import clash_detector_bp
from utils.schedule_clash_engine import (
    ScheduleClashError,
    detect_schedule_clashes,
    render_clash_resolution_markdown,
)


@pytest.fixture
def standalone_clash_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-clash-secret"
    test_app.register_blueprint(clash_detector_bp)
    return test_app


def test_detects_exact_collision_and_tight_transition_under_30_minutes():
    # Event 1: 10:00 - 11:30 (Google)
    # Event 2: 11:00 - 12:00 (Microsoft) -> overlaps Google by 30 mins (exact_collision)
    # Event 3: 12:15 - 13:15 (Amazon) -> starts 15 mins after Microsoft ends (< 30 mins tight_transition)
    # Event 4: 14:00 - 15:00 (Adobe) -> starts 45 mins after Amazon ends (clear, >= 30 mins)
    analysis = detect_schedule_clashes(
        raw_events=[
            {
                "company": "Google",
                "round_name": "OA",
                "stage": "online_assessment",
                "drive_date": "2026-12-10",
                "start_time": "10:00",
                "end_time": "11:30",
                "priority_tier": 1,
            },
            {
                "company": "Microsoft",
                "round_name": "Final HR",
                "stage": "final_hr",
                "drive_date": "2026-12-10",
                "start_time": "11:00",
                "end_time": "12:00",
                "priority_tier": 1,
            },
            {
                "company": "Amazon",
                "round_name": "Tech Round",
                "stage": "technical_interview",
                "drive_date": "2026-12-10",
                "start_time": "12:15",
                "end_time": "13:15",
                "priority_tier": 2,
            },
            {
                "company": "Adobe",
                "round_name": "Tech Round",
                "stage": "technical_interview",
                "drive_date": "2026-12-10",
                "start_time": "14:00",
                "end_time": "15:00",
                "priority_tier": 2,
            },
        ],
        reference_date=date(2026, 12, 5),
    )

    assert analysis["countdown"]["days_remaining"] == 5
    assert analysis["summary"]["exact_collisions"] == 1
    assert analysis["summary"]["tight_transitions"] == 1
    assert analysis["summary"]["total_alerts"] == 2

    collision = [c for c in analysis["conflicts"] if c["type"] == "exact_collision"][0]
    assert collision["overlap_minutes"] == 30
    # Microsoft (Final HR, Tier 1) outweighs Google (OA, Tier 1)
    assert collision["resolution"]["recommended_primary_company"] == "Microsoft"
    assert len(collision["resolution"]["steps"]) >= 2

    tight = [c for c in analysis["conflicts"] if c["type"] == "tight_transition"][0]
    assert tight["gap_minutes"] == 15

    by_comp = {e["company"]: e for e in analysis["events"]}
    assert by_comp["Adobe"]["status"] == "clear"

    md = render_clash_resolution_markdown(analysis)
    assert "# Campus Placement Drive Schedule & Conflict Resolution Plan" in md
    assert "Exact Time Collision" in md
    assert "Tight Transition (< 30m Buffer)" in md


def test_validation_rejects_end_before_start_or_empty_events():
    with pytest.raises(ScheduleClashError, match="at least one scheduled company drive"):
        detect_schedule_clashes([])

    with pytest.raises(ScheduleClashError, match="must be after its start time"):
        detect_schedule_clashes(
            [
                {
                    "company": "Flipkart",
                    "drive_date": "2026-12-12",
                    "start_time": "14:00",
                    "end_time": "13:00",
                }
            ]
        )


def test_clash_detector_blueprint_routes(standalone_clash_app):
    client = standalone_clash_app.test_client()

    page = client.get("/clash-detector")
    assert page.status_code == 200
    assert "Placement Season Countdown & Drive Clash Detector" in page.get_data(as_text=True)

    payload = {
        "events": [
            {
                "company": "Zoho",
                "round_name": "Coding Round",
                "drive_date": "2026-12-15",
                "start_time": "09:30",
                "end_time": "11:00",
            },
            {
                "company": "TCS",
                "round_name": "NQT",
                "drive_date": "2026-12-15",
                "start_time": "11:10",
                "end_time": "12:30",
            },
        ]
    }

    detect_resp = client.post("/api/drives/detect-clashes", json=payload)
    assert detect_resp.status_code == 200
    body = detect_resp.get_json()
    assert body["success"] is True
    assert body["summary"]["tight_transitions"] == 1

    export_resp = client.post("/api/drives/export-plan.md", json=payload)
    assert export_resp.status_code == 200
    assert "text/markdown" in export_resp.headers["Content-Type"]
