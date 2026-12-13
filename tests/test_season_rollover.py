"""Tests for placement season rollover dry run, export, apply, active view hiding, and undo (#1139)."""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

if importlib.util.find_spec("dotenv") is None and "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

HAS_FLASK = importlib.util.find_spec("flask") is not None

import config  # noqa: E402
from db.migrations import run_migrations  # noqa: E402
from db.tracker import get_calendar_events, get_job_applications, save_calendar_event, save_job_application  # noqa: E402
from db.users import create_user  # noqa: E402
from utils.application_tracker import create_application, list_applications  # noqa: E402
from utils.drive_logistics_engine import create_logistics_plan, list_logistics_plans  # noqa: E402
from utils.season_rollover_service import (  # noqa: E402
    RolloverUndoExpiredError,
    SeasonRolloverError,
    apply_season_rollover,
    export_rollover_data,
    is_user_read_only,
    list_rollover_audit_logs,
    list_season_rollovers,
    preview_season_rollover,
    undo_season_rollover,
)


def _seed_sample_season(db_path: str) -> None:
    """Populates a fresh migrated DB with old-season and new-season records plus batches."""
    run_migrations(db_path)

    # Graduated 2026 student + active 2027 student + admin account
    create_user("usr-2026", "Graduated Student", "grad2026@campus.edu", "hash1")
    create_user("usr-2027", "Current Junior", "curr2027@campus.edu", "hash2")
    create_user("usr-admin", "Placement Officer", "admin@campus.edu", "hash3")

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS application_deadline_reminders (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                source_type TEXT NOT NULL DEFAULT 'job_application',
                source_id TEXT NOT NULL,
                title TEXT NOT NULL,
                company_name TEXT NOT NULL,
                deadline_date TEXT NOT NULL,
                urgency_level TEXT NOT NULL DEFAULT 'upcoming',
                is_acknowledged INTEGER NOT NULL DEFAULT 0,
                notification_dispatched_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                archived_at TEXT,
                archived_season TEXT,
                rollover_id TEXT,
                UNIQUE(student_id, source_id, deadline_date)
            )
            """
        )
        conn.execute(
            """
            INSERT INTO student_profiles (student_id, full_name, email, department, grad_year)
            VALUES
                ('usr-2026', 'Graduated Student', 'grad2026@campus.edu', 'CSE', 2026),
                ('usr-2027', 'Current Junior', 'curr2027@campus.edu', 'CSE', 2027)
            """
        )
        cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "role" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'student'")
        conn.execute("UPDATE users SET role = 'admin' WHERE id = 'usr-admin'")
        # Announcements: 1 expired before cutoff, 1 active after cutoff
        conn.execute(
            """
            INSERT INTO announcements (id, text, severity, start_time, end_time, is_active, created_by)
            VALUES
                ('ann-old', '2026 Season Kickoff Notice', 'info', '2025-08-01T00:00:00Z', '2026-05-15T23:59:59Z', 1, 'usr-admin'),
                ('ann-new', '2027 Placement Registration Open', 'info', '2026-06-01T00:00:00Z', '2027-12-31T23:59:59Z', 1, 'usr-admin')
            """
        )
        # Reminders: 1 old, 1 upcoming
        conn.execute(
            """
            INSERT INTO application_deadline_reminders (id, student_id, source_type, source_id, title, company_name, deadline_date, urgency_level)
            VALUES
                ('rem-old', 'usr-2026', 'job_application', 'job-old', 'Old Drive Reminder', 'AlphaCorp', '2026-04-01', 'overdue'),
                ('rem-new', 'usr-2027', 'job_application', 'job-new', 'New Drive Reminder', 'BetaCorp', '2026-08-20', 'upcoming')
            """
        )
        conn.commit()
    finally:
        conn.close()

    # Legacy job_applications
    save_job_application(
        app_id="job-old",
        student_id="usr-2026",
        company_name="AlphaCorp",
        role_title="SDE",
        application_date="2026-02-10",
        deadline_date="2026-03-01",
        db_path=db_path,
    )
    save_job_application(
        app_id="job-new",
        student_id="usr-2027",
        company_name="BetaCorp",
        role_title="SDE Intern",
        application_date="2026-07-01",
        deadline_date="2026-09-01",
        db_path=db_path,
    )

    # Calendar events
    save_calendar_event(
        event_id="cal-old",
        student_id="usr-2026",
        title="AlphaCorp Campus Drive",
        event_type="drive",
        event_date="2026-03-10",
        db_path=db_path,
    )
    save_calendar_event(
        event_id="cal-new",
        student_id="usr-2027",
        title="BetaCorp PPT",
        event_type="drive",
        event_date="2026-08-15",
        db_path=db_path,
    )

    # New placement_applications + drive_logistics_plans
    create_application(
        user_id="usr-2026",
        data={
            "company": "AlphaCorp",
            "role": "Graduate Analyst",
            "deadline": "2026-04-10",
            "status": "applied",
        },
        db_path=db_path,
    )
    create_application(
        user_id="usr-2027",
        data={
            "company": "BetaCorp",
            "role": "Summer Intern",
            "deadline": "2026-08-25",
            "status": "saved",
        },
        db_path=db_path,
    )
    create_logistics_plan(
        user_id="usr-2026",
        payload={
            "company_name": "AlphaCorp",
            "venue_name": "Main Auditorium",
            "drive_mode": "on_campus",
            "dress_code": "business_formal",
            "drive_date": "2026-04-12",
            "reporting_time": "09:00",
        },
        db_path=db_path,
    )
    create_logistics_plan(
        user_id="usr-2027",
        payload={
            "company_name": "BetaCorp",
            "venue_name": "Seminar Hall B",
            "drive_mode": "on_campus",
            "dress_code": "smart_business_casual",
            "drive_date": "2026-09-10",
            "reporting_time": "10:00",
        },
        db_path=db_path,
    )


class TestSeasonRolloverService(unittest.TestCase):
    """Covers dry run, pre-change export, apply, active filtering, and time-bounded undo."""

    def test_dry_run_reports_exact_counts_and_mutates_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = str(Path(tmp_dir) / "rollover.db")
            with patch.object(config, "DATABASE_PATH", db_path):
                _seed_sample_season(db_path)

                preview = preview_season_rollover(
                    cutoff_date="2026-06-01",
                    graduated_batch_year=2026,
                    season_label="2025-26",
                    db_path=db_path,
                )
                self.assertTrue(preview["dry_run"])
                counts = preview["counts"]
                self.assertEqual(counts["job_applications"], 1)
                self.assertEqual(counts["placement_applications"], 1)
                self.assertEqual(counts["applications"], 2)
                self.assertEqual(counts["drives"], 1)
                self.assertEqual(counts["calendar_events"], 1)
                self.assertEqual(counts["announcements"], 1)
                self.assertEqual(counts["reminders"], 1)
                self.assertEqual(counts["alumni_profiles"], 1)
                self.assertEqual(counts["alumni_users"], 1)
                self.assertEqual(counts["total_archived_records"], 6)

                # Confirm zero DB side effects from dry run
                self.assertFalse(is_user_read_only("usr-2026", db_path=db_path))
                self.assertEqual(len(get_job_applications("usr-2026", db_path=db_path)), 1)
                self.assertEqual(len(list_logistics_plans("usr-2026", db_path=db_path)), 1)
                self.assertEqual(list_season_rollovers(db_path=db_path), [])

                # Export before changing anything
                json_text, mime, fname = export_rollover_data(
                    cutoff_date="2026-06-01",
                    graduated_batch_year=2026,
                    season_label="2025-26",
                    fmt="json",
                    admin_id="usr-admin",
                    db_path=db_path,
                )
                self.assertIn("application/json", mime)
                self.assertTrue(fname.endswith(".json"))
                exported = json.loads(json_text)
                self.assertEqual(exported["counts"]["total_archived_records"], 6)
                self.assertEqual(len(exported["records"]["announcements"]), 1)

    def test_apply_archives_from_active_views_marks_alumni_and_exports_archive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = str(Path(tmp_dir) / "rollover.db")
            with patch.object(config, "DATABASE_PATH", db_path):
                _seed_sample_season(db_path)

                base_time = datetime(2026, 6, 15, 10, 0, 0, tzinfo=timezone.utc)
                res = apply_season_rollover(
                    admin_id="usr-admin",
                    cutoff_date="2026-06-01",
                    graduated_batch_year=2026,
                    season_label="2025-26",
                    undo_window_days=14,
                    now_dt=base_time,
                    db_path=db_path,
                )
                self.assertEqual(res["status"], "applied")
                self.assertEqual(res["counts"]["total_archived_records"], 6)
                self.assertEqual(res["counts"]["alumni_users"], 1)

                # Archived old records vanish from active views
                self.assertEqual(get_job_applications("usr-2026", db_path=db_path), [])
                self.assertEqual(list_applications("usr-2026", db_path=db_path), [])
                self.assertEqual(list_logistics_plans("usr-2026", db_path=db_path), [])
                self.assertEqual(get_calendar_events("usr-2026", db_path=db_path), [])
                with sqlite3.connect(db_path) as c:
                    active_rem = c.execute(
                        "SELECT id FROM application_deadline_reminders WHERE archived_at IS NULL"
                    ).fetchall()
                    self.assertEqual([r[0] for r in active_rem], ["rem-new"])
                    active_ann = c.execute(
                        "SELECT id, is_active FROM announcements WHERE archived_at IS NULL"
                    ).fetchall()
                    self.assertEqual(active_ann, [("ann-new", 1)])

                # Newer 2027 records remain active
                self.assertEqual(len(get_job_applications("usr-2027", db_path=db_path)), 1)
                self.assertEqual(len(list_applications("usr-2027", db_path=db_path)), 1)
                self.assertEqual(len(list_logistics_plans("usr-2027", db_path=db_path)), 1)
                self.assertEqual(len(get_calendar_events("usr-2027", db_path=db_path)), 1)

                # Include archived explicitly + export archived snapshot
                self.assertEqual(
                    len(get_job_applications("usr-2026", db_path=db_path, include_archived=True)),
                    1,
                )
                csv_text, csv_mime, _ = export_rollover_data(
                    rollover_id=res["rollover_id"],
                    fmt="csv",
                    admin_id="usr-admin",
                    db_path=db_path,
                )
                self.assertIn("text/csv", csv_mime)
                self.assertIn("AlphaCorp", csv_text)
                self.assertIn("2026 Season Kickoff Notice", csv_text)

                # Graduated batch marked read-only alumni; junior and admin stay writable
                self.assertTrue(is_user_read_only("usr-2026", db_path=db_path))
                self.assertFalse(is_user_read_only("usr-2027", db_path=db_path))
                self.assertFalse(is_user_read_only("usr-admin", db_path=db_path))

                # Audit log contains apply & export entries
                logs = list_rollover_audit_logs(db_path=db_path)
                actions = [entry["action"] for entry in logs]
                self.assertIn("apply", actions)
                self.assertIn("export_archive", actions)

    def test_undo_within_window_restores_all_data_and_expired_window_rejects(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = str(Path(tmp_dir) / "rollover.db")
            with patch.object(config, "DATABASE_PATH", db_path):
                _seed_sample_season(db_path)

                t0 = datetime(2026, 6, 15, 10, 0, 0, tzinfo=timezone.utc)
                res = apply_season_rollover(
                    admin_id="usr-admin",
                    cutoff_date="2026-06-01",
                    graduated_batch_year=2026,
                    season_label="2025-26",
                    undo_window_days=7,
                    now_dt=t0,
                    db_path=db_path,
                )
                rid = res["rollover_id"]

                # Past undo window -> must fail
                with self.assertRaises(RolloverUndoExpiredError):
                    undo_season_rollover(
                        rollover_id=rid,
                        admin_id="usr-admin",
                        now_dt=t0 + timedelta(days=8),
                        db_path=db_path,
                    )

                # Within undo window -> restores everything cleanly
                undone = undo_season_rollover(
                    rollover_id=rid,
                    admin_id="usr-admin",
                    now_dt=t0 + timedelta(days=3),
                    db_path=db_path,
                )
                self.assertEqual(undone["status"], "undone")
                self.assertFalse(is_user_read_only("usr-2026", db_path=db_path))
                self.assertEqual(len(get_job_applications("usr-2026", db_path=db_path)), 1)
                self.assertEqual(len(list_applications("usr-2026", db_path=db_path)), 1)
                self.assertEqual(len(list_logistics_plans("usr-2026", db_path=db_path)), 1)
                self.assertEqual(len(get_calendar_events("usr-2026", db_path=db_path)), 1)
                with sqlite3.connect(db_path) as c:
                    restored_rem = c.execute(
                        "SELECT id FROM application_deadline_reminders WHERE student_id = 'usr-2026' AND archived_at IS NULL"
                    ).fetchall()
                    self.assertEqual([r[0] for r in restored_rem], ["rem-old"])
                    restored_ann = c.execute(
                        "SELECT is_active, archived_at FROM announcements WHERE id = 'ann-old'"
                    ).fetchone()
                    self.assertEqual(restored_ann, (1, None))

                # Double undo rejected
                with self.assertRaises(SeasonRolloverError):
                    undo_season_rollover(
                        rollover_id=rid,
                        admin_id="usr-admin",
                        now_dt=t0 + timedelta(days=4),
                        db_path=db_path,
                    )

                actions = [entry["action"] for entry in list_rollover_audit_logs(db_path=db_path)]
                self.assertIn("undo", actions)


@unittest.skipUnless(HAS_FLASK, "Flask required for admin HTTP route and read-only guard tests")
class TestSeasonRolloverAdminRoutes(unittest.TestCase):
    """End-to-end Flask route tests for admin rollover endpoints and alumni read-only guard."""

    def test_admin_endpoints_and_alumni_readonly_enforcement(self) -> None:
        from routes import create_app
        from utils.announcement_service import list_all_announcements
        from utils.deadline_reminders import list_student_reminders

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = str(Path(tmp_dir) / "rollover_http.db")
            with patch.object(config, "DATABASE_PATH", db_path):
                _seed_sample_season(db_path)
                app = create_app(
                    {
                        "TESTING": True,
                        "DATABASE_PATH": db_path,
                        "WTF_CSRF_ENABLED": False,
                    }
                )
                client = app.test_client()
                headers = {"X-Admin-Key": config.ADMIN_SECRET_KEY}

                # 1. Dry-run API
                prev_resp = client.post(
                    "/api/admin/season-rollover/preview",
                    json={"cutoff_date": "2026-06-01", "graduated_batch_year": 2026, "season_label": "2025-26"},
                    headers=headers,
                )
                self.assertEqual(prev_resp.status_code, 200)
                self.assertEqual(prev_resp.get_json()["counts"]["total_archived_records"], 6)

                # 2. Apply API
                app_resp = client.post(
                    "/api/admin/season-rollover/apply",
                    json={"cutoff_date": "2026-06-01", "graduated_batch_year": 2026, "season_label": "2025-26"},
                    headers=headers,
                )
                self.assertEqual(app_resp.status_code, 200)
                rid = app_resp.get_json()["rollover_id"]
                self.assertEqual(list_student_reminders("usr-2026"), [])
                self.assertEqual([a["id"] for a in list_all_announcements()], ["ann-new"])

                # 3. Graduated alumni user blocked on mutations (403)
                with client.session_transaction() as sess:
                    sess["user_id"] = "usr-2026"
                blocked = client.post("/api/applications", json={"company": "Test", "role": "SWE"})
                self.assertEqual(blocked.status_code, 403)
                self.assertEqual(blocked.get_json().get("error"), "alumni_read_only")

                # 4. Undo API
                undo_resp = client.post(f"/api/admin/season-rollover/{rid}/undo", headers=headers)
                self.assertEqual(undo_resp.status_code, 200)
                self.assertEqual(undo_resp.get_json()["status"], "undone")


if __name__ == "__main__":
    unittest.main()
