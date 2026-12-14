import json
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest

from app import app
from config import Config
from utils.application_tracker import (
    ApplicationTrackerError,
    compute_deadline_metadata,
    create_application,
    export_applications_json,
    import_applications_json,
    list_applications,
    update_application,
)


@pytest.fixture
def isolated_tracker_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_tracker.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


def test_create_filter_and_sort_applications(isolated_tracker_db):
    user_id = "user-student-1"
    create_application(
        user_id=user_id,
        data={
            "company": "Zoho",
            "role": "Member Technical Staff",
            "link": "https://careers.zoho.com/mts",
            "deadline": "2026-12-10",
            "status": "applied",
            "notes": "Submitted via referral",
        },
        db_path=isolated_tracker_db,
    )
    create_application(
        user_id=user_id,
        data={
            "company": "Adobe",
            "role": "Product Intern",
            "link": "https://adobe.wd5.myworkdayjobs.com/intern",
            "deadline": "2026-12-03",
            "status": "online_assessment",
            "notes": "HackerRank test link received",
        },
        db_path=isolated_tracker_db,
    )
    create_application(
        user_id=user_id,
        data={
            "company": "Google",
            "role": "SDE-1",
            "status": "interview",
        },
        db_path=isolated_tracker_db,
    )

    # Sort by company ascending
    by_company = list_applications(
        user_id=user_id,
        status_filter="all",
        sort_by="company",
        sort_dir="asc",
        db_path=isolated_tracker_db,
    )
    assert [a["company"] for a in by_company] == ["Adobe", "Google", "Zoho"]

    # Filter by status = online_assessment
    oa_only = list_applications(
        user_id=user_id,
        status_filter="online_assessment",
        db_path=isolated_tracker_db,
    )
    assert len(oa_only) == 1
    assert oa_only[0]["company"] == "Adobe"


def test_deadline_within_3_days_highlight_logic():
    ref = date(2026, 12, 1)

    # 0 days remaining -> highlighted
    assert compute_deadline_metadata("2026-12-01", "applied", ref)["is_due_within_3_days"] is True
    # 3 days remaining -> highlighted
    assert compute_deadline_metadata("2026-12-04", "saved", ref)["is_due_within_3_days"] is True
    # 4 days remaining -> NOT highlighted as <= 3 days
    assert compute_deadline_metadata("2026-12-05", "saved", ref)["is_due_within_3_days"] is False
    # Terminal status ('offer' or 'rejected') -> NOT highlighted even if within 3 days
    assert compute_deadline_metadata("2026-12-02", "offer", ref)["is_due_within_3_days"] is False
    assert compute_deadline_metadata("2026-12-02", "rejected", ref)["is_due_within_3_days"] is False


def test_json_export_and_import_round_trip(isolated_tracker_db):
    user_a = "user-export"
    user_b = "user-import"

    created = create_application(
        user_id=user_a,
        data={
            "company": "Microsoft",
            "role": "Software Engineer",
            "link": "https://careers.microsoft.com/sde",
            "deadline": (date.today() + timedelta(days=2)).isoformat(),
            "status": "interview",
            "notes": "Round 2 system design",
        },
        db_path=isolated_tracker_db,
    )
    update_application(
        user_id=user_a,
        app_id=created["id"],
        updates={"status": "offer"},
        db_path=isolated_tracker_db,
    )

    exported = export_applications_json(user_id=user_a, db_path=isolated_tracker_db)
    assert exported["count"] == 1
    assert exported["applications"][0]["status"] == "offer"

    # Import into another user's tracker
    import_summary = import_applications_json(
        user_id=user_b,
        raw_payload=json.dumps(exported),
        db_path=isolated_tracker_db,
    )
    assert import_summary["imported_count"] == 1

    imported_items = list_applications(user_id=user_b, db_path=isolated_tracker_db)
    assert len(imported_items) == 1
    assert imported_items[0]["company"] == "Microsoft"
    assert imported_items[0]["status"] == "offer"


def test_invalid_url_and_bad_import_rejected(isolated_tracker_db):
    with pytest.raises(ApplicationTrackerError, match="valid HTTP or HTTPS URL"):
        create_application(
            user_id="user-val",
            data={"company": "Acme", "role": "SDE", "link": "javascript:alert(1)"},
            db_path=isolated_tracker_db,
        )

    with pytest.raises(ApplicationTrackerError, match="Invalid JSON"):
        import_applications_json(
            user_id="user-val",
            raw_payload="{not-valid-json",
            db_path=isolated_tracker_db,
        )


def test_http_endpoints_end_to_end(isolated_tracker_db):
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False

    client = app.test_client()
    soon_deadline = (date.today() + timedelta(days=2)).isoformat()

    resp = client.post(
        "/api/applications",
        json={
            "company": "Flipkart",
            "role": "SDE-1",
            "link": "https://www.flipkartcareers.com/sde1",
            "deadline": soon_deadline,
            "status": "online_assessment",
            "notes": "Coding round this week",
        },
    )
    assert resp.status_code == 201
    created = resp.get_json()["application"]
    assert created["is_due_within_3_days"] is True

    # Export endpoint
    export_resp = client.get("/api/applications/export")
    assert export_resp.status_code == 200
    assert export_resp.get_json()["count"] == 1

    # Import endpoint
    import_resp = client.post(
        "/api/applications/import",
        json={
            "applications": [
                {
                    "company": "Atlassian",
                    "role": "Backend Engineer",
                    "status": "saved",
                }
            ]
        },
    )
    assert import_resp.status_code == 200
    assert import_resp.get_json()["imported_count"] == 1
