
import json
import pytest
from unittest.mock import patch

import config
from db.migrations import init_db as init_versioned_db
from db.tracker import save_job_contact
from utils.application_timeline_service import log_application_activity
from utils.drive_day_checklist import CATEGORIES
from utils.database import (
    get_db_connection,
    init_db as init_legacy_db,
    merge_job_applications,
    save_job_application,
)


@pytest.fixture
def isolated_db(tmp_path):
    db_path = tmp_path / "application_merge_test.db"

    with patch.object(config, "DATABASE_PATH", str(db_path)):
        init_legacy_db()
        init_versioned_db()
        yield db_path


def _create_application(app_id, student_id, notes, url):
    save_job_application(
        app_id=app_id,
        student_id=student_id,
        company_name="Google",
        role_title="Software Engineer",
        status="Applied",
        job_url=url,
        notes=notes,
    )


def test_merge_preserves_notes_and_transfers_contacts(isolated_db):
    _create_application(
        "app-primary",
        "student-1",
        "Primary application note",
        "https://careers.google.com/jobs/123",
    )
    _create_application(
        "app-duplicate",
        "student-1",
        "Duplicate application note",
        "https://careers.google.com/jobs/123",
    )

    save_job_contact(
        contact_id="contact-1",
        application_id="app-duplicate",
        student_id="student-1",
        name="Recruiter",
        email="recruiter@example.com",
    )

    result = merge_job_applications(
        "app-primary",
        "app-duplicate",
        "student-1",
    )

    assert result["success"] is True
    assert result["primary_application_id"] == "app-primary"
    assert result["merged_application_id"] == "app-duplicate"

    conn = get_db_connection()
    try:
        primary = conn.execute(
            "SELECT * FROM job_applications WHERE id = ? AND student_id = ?",
            ("app-primary", "student-1"),
        ).fetchone()

        duplicate = conn.execute(
            "SELECT * FROM job_applications WHERE id = ? AND student_id = ?",
            ("app-duplicate", "student-1"),
        ).fetchone()

        contact = conn.execute(
            "SELECT * FROM job_application_contacts WHERE id = ?",
            ("contact-1",),
        ).fetchone()

        assert primary is not None
        assert duplicate is None
        assert "Primary application note" in primary["notes"]
        assert "Duplicate application note" in primary["notes"]
        assert contact is not None
        assert contact["application_id"] == "app-primary"
    finally:
        conn.close()


def test_merge_rejects_unrelated_applications(isolated_db):
    save_job_application(
        app_id="app-one",
        student_id="student-1",
        company_name="Google",
        role_title="Software Engineer",
        status="Applied",
    )
    save_job_application(
        app_id="app-two",
        student_id="student-1",
        company_name="Microsoft",
        role_title="Data Analyst",
        status="Applied",
    )

    with pytest.raises(ValueError, match="do not match"):
        merge_job_applications("app-one", "app-two", "student-1")

    conn = get_db_connection()
    try:
        remaining = conn.execute(
            "SELECT COUNT(*) FROM job_applications WHERE student_id = ?",
            ("student-1",),
        ).fetchone()[0]

        assert remaining == 2
    finally:
        conn.close()


def test_merge_preserves_timeline_rounds_reflections_and_checklists(isolated_db):
    from utils.application_reflections_service import ensure_reflections_tables
    from utils.drive_day_checklist import init_drive_day_checklist_table

    _create_application(
        "app-primary",
        "student-1",
        "Primary notes",
        "https://careers.google.com/jobs/123",
    )
    _create_application(
        "app-duplicate",
        "student-1",
        "Duplicate notes",
        "https://careers.google.com/jobs/123",
    )

    ensure_reflections_tables()
    init_drive_day_checklist_table()

    log_application_activity(
        "app-primary",
        "student-1",
        "Interview",
        previous_status="Applied",
        notes="Primary interview update",
    )
    log_application_activity(
        "app-duplicate",
        "student-1",
        "Assessment",
        previous_status="Applied",
        notes="Duplicate assessment update",
    )

    category = CATEGORIES[0]

    conn = get_db_connection()
    try:
        conn.execute(
            """
            INSERT INTO application_rounds (
                id, application_id, student_id, round_name, round_number, status
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "round-duplicate",
                "app-duplicate",
                "student-1",
                "Technical Interview",
                1,
                "completed",
            ),
        )

        conn.execute(
            """
            INSERT INTO application_round_reflections (
                id, student_id, application_id, round_id, round_name,
                company_name, role_title, went_well, what_was_hard
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "reflection-duplicate",
                "student-1",
                "app-duplicate",
                "round-duplicate",
                "Technical Interview",
                "Google",
                "Software Engineer",
                "Problem solving",
                "Time management",
            ),
        )

        primary_checklist = {
            category: [
                {
                    "id": "shared-item",
                    "label": "Prepare resume",
                    "completed": False,
                }
            ]
        }

        duplicate_checklist = {
            category: [
                {
                    "id": "shared-item",
                    "label": "Prepare resume",
                    "completed": True,
                },
                {
                    "id": "duplicate-item",
                    "label": "Review company",
                    "completed": False,
                },
            ]
        }

        conn.execute(
            """
            INSERT INTO drive_day_checklists (
                id, student_id, application_id, checklist_json,
                total_items, completed_items, completion_percentage
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "checklist-primary",
                "student-1",
                "app-primary",
                json.dumps(primary_checklist),
                1,
                0,
                0.0,
            ),
        )

        conn.execute(
            """
            INSERT INTO drive_day_checklists (
                id, student_id, application_id, checklist_json,
                total_items, completed_items, completion_percentage
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "checklist-duplicate",
                "student-1",
                "app-duplicate",
                json.dumps(duplicate_checklist),
                2,
                1,
                50.0,
            ),
        )

        conn.commit()
    finally:
        conn.close()

    merge_job_applications(
        "app-primary",
        "app-duplicate",
        "student-1",
    )

    conn = get_db_connection()
    try:
        timeline = conn.execute(
            """
            SELECT * FROM job_application_activity_timeline
            WHERE application_id = ? AND student_id = ?
            """,
            ("app-primary", "student-1"),
        ).fetchall()

        assert len(timeline) == 2
        assert {row["notes"] for row in timeline} == {
            "Primary interview update",
            "Duplicate assessment update",
        }

        rounds = conn.execute(
            """
            SELECT * FROM application_rounds
            WHERE application_id = ? AND student_id = ?
            """,
            ("app-primary", "student-1"),
        ).fetchall()

        assert len(rounds) == 1
        assert rounds[0]["id"] == "round-duplicate"

        reflections = conn.execute(
            """
            SELECT * FROM application_round_reflections
            WHERE application_id = ? AND student_id = ?
            """,
            ("app-primary", "student-1"),
        ).fetchall()

        assert len(reflections) == 1
        assert reflections[0]["id"] == "reflection-duplicate"

        checklist_row = conn.execute(
            """
            SELECT * FROM drive_day_checklists
            WHERE application_id = ? AND student_id = ?
            """,
            ("app-primary", "student-1"),
        ).fetchone()

        assert checklist_row is not None

        merged_checklist = json.loads(checklist_row["checklist_json"])
        merged_items = merged_checklist[category]

        assert len(merged_items) == 2

        shared_item = next(
            item for item in merged_items if item["id"] == "shared-item"
        )
        assert shared_item["completed"] is True

        assert checklist_row["total_items"] == 2
        assert checklist_row["completed_items"] == 1
        assert checklist_row["completion_percentage"] == 50.0

        duplicate_checklist = conn.execute(
            """
            SELECT * FROM drive_day_checklists
            WHERE application_id = ? AND student_id = ?
            """,
            ("app-duplicate", "student-1"),
        ).fetchone()

        assert duplicate_checklist is None
    finally:
        conn.close()
