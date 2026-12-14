import tempfile
from datetime import date, time
from pathlib import Path

import pytest
from flask import Flask

from blueprints.drive_logistics import drive_logistics_bp
from config import Config
from utils.drive_logistics_engine import (
    DriveLogisticsError,
    compute_logistics_timeline,
    create_logistics_plan,
    delete_logistics_plan,
    list_logistics_plans,
    normalize_logistics_payload,
    render_printable_itinerary_markdown,
    update_logistics_plan,
)


@pytest.fixture
def isolated_logistics_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_drive_logistics.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_logistics_app(isolated_logistics_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-logistics-secret"
    test_app.register_blueprint(drive_logistics_bp)
    return test_app


def test_wake_up_departure_and_gate_arrival_time_calculations():
    # Reporting at 08:30 with 45m commute + 30m buffer (75m total transit) + 60m morning prep:
    # - Gate Arrival: 08:15
    # - Departure:    07:15
    # - Wake-Up:      06:15
    tl = compute_logistics_timeline(
        drive_date_obj=date(2026, 12, 12),
        reporting_t=time(8, 30),
        commute_minutes=45,
        buffer_minutes=30,
        morning_prep_minutes=60,
    )
    assert tl["reporting_time"] == "08:30"
    assert tl["gate_arrival_time"] == "08:15"
    assert tl["departure_time"] == "07:15"
    assert tl["wake_up_time"] == "06:15"
    assert tl["total_transit_minutes"] == 75
    assert tl["total_lead_time_minutes"] == 135


def test_packing_checklist_persistence_and_printable_markdown_export(isolated_logistics_db):
    user_id = "user-logi-1"
    created = create_logistics_plan(
        user_id=user_id,
        payload={
            "company_name": "TCS Pool Drive",
            "venue_name": "DYPCOE Auditorium, Akurdi",
            "venue_address": "Gate 1, Akurdi, Pune",
            "drive_mode": "pool_campus",
            "dress_code": "business_formal",
            "drive_date": "2026-12-14",
            "reporting_time": "09:00",
            "commute_minutes": 50,
            "buffer_minutes": 25,
            "morning_prep_minutes": 60,
            "transport_mode": "Pune Metro",
            "checklist": [
                {"id": "college_id", "checked": True},
                {"id": "printed_resumes", "checked": True},
            ],
        },
        db_path=isolated_logistics_db,
    )

    assert created["packed_count"] == 2
    checklist_ids = {item["id"] for item in created["checklist"]}
    assert {"college_id", "printed_resumes", "passport_photos", "laptop_charger"}.issubset(
        checklist_ids
    )

    md = render_printable_itinerary_markdown(created)
    assert "# Campus Drive Travel & Venue Logistics Itinerary — TCS Pool Drive" in md
    assert "| **Wake-Up Alarm** |" in md
    assert "| **Leave Home / Hostel** |" in md
    assert "- [x] **[Identity & Entry]** College Photo ID Card" in md
    assert "- [ ] **[Documents]** 4 Recent Passport-Size Color Photographs" in md

    updated = update_logistics_plan(
        user_id=user_id,
        plan_id=created["id"],
        updates={"commute_minutes": 60},
        db_path=isolated_logistics_db,
    )
    assert updated["commute_minutes"] == 60

    assert delete_logistics_plan(
        user_id=user_id, plan_id=created["id"], db_path=isolated_logistics_db
    ) is True
    assert list_logistics_plans(user_id=user_id, db_path=isolated_logistics_db) == []


def test_validation_rejects_missing_company_or_venue():
    with pytest.raises(DriveLogisticsError, match="Company name is required"):
        normalize_logistics_payload({"venue_name": "Main Hall", "drive_date": "2026-12-15", "reporting_time": "09:00"})

    with pytest.raises(DriveLogisticsError, match="Venue or campus name is required"):
        normalize_logistics_payload({"company_name": "Wipro", "drive_date": "2026-12-15", "reporting_time": "09:00"})


def test_drive_logistics_blueprint_routes(standalone_logistics_app):
    client = standalone_logistics_app.test_client()

    page = client.get("/drive-logistics")
    assert page.status_code == 200
    assert "Campus Drive Travel, Commute & Venue Logistics Planner" in page.get_data(as_text=True)

    create_resp = client.post(
        "/api/drive-logistics/plans",
        json={
            "company_name": "Accenture",
            "venue_name": "Hinjawadi Phase 1 IT Park",
            "drive_mode": "off_campus_office",
            "drive_date": "2026-12-18",
            "reporting_time": "09:30",
            "commute_minutes": 60,
            "buffer_minutes": 30,
            "morning_prep_minutes": 60,
        },
    )
    assert create_resp.status_code == 201
    plan = create_resp.get_json()["plan"]
    assert plan["timeline"]["departure_time"] == "08:00"
    assert plan["timeline"]["wake_up_time"] == "07:00"

    export_resp = client.get(f"/api/drive-logistics/plans/{plan['id']}/export.md")
    assert export_resp.status_code == 200
    assert "text/markdown" in export_resp.headers["Content-Type"]
    assert b"# Campus Drive Travel & Venue Logistics Itinerary" in export_resp.data
