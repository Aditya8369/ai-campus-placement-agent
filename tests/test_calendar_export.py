import pytest
from flask import Flask

from blueprints.calendar_export import calendar_export_bp
from utils.ics_builder import (
    ICSBuilderError,
    build_schedule_events,
    escape_ics_text,
    fold_ics_line,
    generate_ics_calendar,
)


@pytest.fixture
def standalone_calendar_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(calendar_export_bp)
    return test_app


def test_rfc5545_escaping_and_75_octet_line_folding():
    escaped = escape_ics_text("Round 1; Coding, System Design\nRoom 204\\A")
    assert escaped == r"Round 1\; Coding\, System Design\nRoom 204\\A"

    long_summary = "SUMMARY:" + ("A" * 160)
    folded = fold_ics_line(long_summary, max_octets=75)
    segments = folded.split("\r\n ")
    assert len(segments) >= 3
    assert len(segments[0].encode("utf-8")) <= 75
    for seg in segments[1:]:
        assert len(seg.encode("utf-8")) + 1 <= 75


def test_generate_ics_calendar_produces_valid_rfc5545_bundle():
    ics_text = generate_ics_calendar(
        {
            "drives": [
                {
                    "company": "Google",
                    "round_name": "Online Assessment",
                    "drive_date": "2026-12-05",
                    "drive_time": "10:00",
                    "duration_minutes": 90,
                    "location": "Online Portal",
                    "notes": "Focus on Graphs, DP; bring ID",
                }
            ],
            "study_start_date": "2026-12-01",
            "daily_study_hours": 2.0,
            "study_start_time": "19:00",
            "reminder_minutes": [1440, 60],
        }
    )

    # RFC 5545 requires CRLF line endings
    assert "\r\n" in ics_text
    assert ics_text.startswith("BEGIN:VCALENDAR\r\n")
    assert ics_text.endswith("END:VCALENDAR\r\n")
    assert "VERSION:2.0\r\n" in ics_text
    assert "PRODID:-//AI Campus Placement Agent//" in ics_text

    # 1 company drive + 5 daily study blocks (Dec 1..Dec 5 inclusive) = 6 VEVENTs
    assert ics_text.count("BEGIN:VEVENT\r\n") == 6
    assert ics_text.count("END:VEVENT\r\n") == 6

    # Verify 24h (-P1D) and 1h (-PT1H) VALARM triggers are present
    assert "TRIGGER:-P1D\r\n" in ics_text
    assert "TRIGGER:-PT1H\r\n" in ics_text


def test_validation_rejects_missing_drives_or_invalid_hours():
    with pytest.raises(ICSBuilderError, match="at least one company drive"):
        generate_ics_calendar({"drives": []})

    with pytest.raises(ICSBuilderError, match="between 0 and 12"):
        generate_ics_calendar(
            {
                "drives": [{"company": "Amazon", "drive_date": "2026-12-10"}],
                "daily_study_hours": 15,
            }
        )


def test_calendar_export_blueprint_routes(standalone_calendar_app):
    client = standalone_calendar_app.test_client()

    page = client.get("/calendar-export")
    assert page.status_code == 200
    assert "Campus Drive Calendar" in page.get_data(as_text=True)

    payload = {
        "drives": [
            {
                "company": "Microsoft",
                "round_name": "Technical Interview",
                "drive_date": "2026-12-08",
                "drive_time": "11:00",
            }
        ],
        "study_start_date": "2026-12-06",
        "daily_study_hours": 1.5,
        "reminder_minutes": [1440, 60],
    }

    preview_resp = client.post("/api/calendar/preview", json=payload)
    assert preview_resp.status_code == 200
    preview_data = preview_resp.get_json()
    assert preview_data["success"] is True
    assert preview_data["drive_events_count"] == 1
    assert preview_data["study_events_count"] == 3

    export_resp = client.post("/api/calendar/export-ics", json=payload)
    assert export_resp.status_code == 200
    assert "text/calendar" in export_resp.headers["Content-Type"]
    assert "campus_placement_schedule.ics" in export_resp.headers["Content-Disposition"]
    assert b"BEGIN:VCALENDAR\r\n" in export_resp.data
