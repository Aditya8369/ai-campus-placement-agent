"""Tests for personal webcal/ICS calendar feed tokens, output, privacy, and headers (#1136)."""

import importlib.util
import sqlite3
import sys
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Lightweight fallback stubs when running core tests without optional runtime deps installed.
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

HAS_FLASK = importlib.util.find_spec("flask") is not None

if not HAS_FLASK and "utils.database" not in sys.modules:
    db_stub = types.ModuleType("utils.database")
    db_stub.get_db_connection = lambda: sqlite3.connect(":memory:")
    sys.modules["utils.database"] = db_stub

from db.migrations import _migration_022_calendar_feed_tokens  # noqa: E402
from utils.calendar_feed_service import (  # noqa: E402
    build_user_calendar_feed_ics,
    disable_calendar_feed,
    enable_calendar_feed,
    ensure_calendar_feed_tables,
    get_calendar_feed_status,
    regenerate_calendar_feed_token,
    resolve_user_for_feed_token,
)


def _create_isolated_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    ensure_calendar_feed_tables(conn)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE preparation_calendar_events (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            title TEXT NOT NULL,
            event_type TEXT NOT NULL DEFAULT 'preparation',
            event_date TEXT NOT NULL,
            event_time TEXT,
            company_name TEXT,
            description TEXT,
            priority TEXT NOT NULL DEFAULT 'Medium',
            completed INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE job_applications (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            company_name TEXT NOT NULL,
            role_title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Applied',
            application_date TEXT NOT NULL,
            job_description TEXT,
            notes TEXT,
            deadline_date TEXT,
            is_archived INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE application_deadline_reminders (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            source_type TEXT NOT NULL DEFAULT 'job_application',
            source_id TEXT NOT NULL,
            title TEXT NOT NULL,
            company_name TEXT NOT NULL,
            deadline_date TEXT NOT NULL,
            urgency_level TEXT NOT NULL DEFAULT 'upcoming',
            is_acknowledged INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE company_profiles (
            id TEXT PRIMARY KEY,
            company_name TEXT UNIQUE NOT NULL,
            hiring_tier TEXT NOT NULL DEFAULT 'Tier 1',
            drive_date TEXT,
            is_active INTEGER NOT NULL DEFAULT 1
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE user_company_watchlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            company_id TEXT NOT NULL,
            company_name TEXT NOT NULL,
            notes TEXT
        )
        """
    )
    conn.commit()
    return conn


def _extract_uids(ics_text: str) -> list[str]:
    unfolded = ics_text.replace("\r\n ", "")
    return [line[4:] for line in unfolded.split("\r\n") if line.startswith("UID:")]


class TestCalendarFeedTokenLifecycle(unittest.TestCase):
    """Verifies per-user token creation, immediate revocation on regenerate, and disable/enable."""

    def setUp(self):
        self.conn = _create_isolated_db()

    def tearDown(self):
        self.conn.close()

    def test_token_generation_regeneration_and_disable_flow(self):
        empty_status = get_calendar_feed_status("stu_1", auto_create=False, conn=self.conn)
        self.assertFalse(empty_status["has_token"])
        self.assertFalse(empty_status["is_enabled"])
        self.assertIsNone(empty_status["feed_token"])

        initial = get_calendar_feed_status("stu_1", auto_create=True, conn=self.conn)
        self.assertTrue(initial["has_token"])
        self.assertTrue(initial["is_enabled"])
        tok_1 = initial["feed_token"]
        self.assertGreaterEqual(len(tok_1), 32)
        self.assertEqual(resolve_user_for_feed_token(tok_1, conn=self.conn), "stu_1")

        # Regenerating immediately invalidates tok_1
        rotated = regenerate_calendar_feed_token("stu_1", conn=self.conn)
        tok_2 = rotated["feed_token"]
        self.assertNotEqual(tok_1, tok_2)
        self.assertIsNone(resolve_user_for_feed_token(tok_1, conn=self.conn))
        self.assertEqual(resolve_user_for_feed_token(tok_2, conn=self.conn), "stu_1")

        # Disabling immediately invalidates tok_2 and hides active URL
        disabled = disable_calendar_feed("stu_1", conn=self.conn)
        self.assertFalse(disabled["is_enabled"])
        self.assertIsNone(disabled["feed_token"])
        self.assertIsNone(resolve_user_for_feed_token(tok_2, conn=self.conn))

        # Re-enabling restores feed access
        enabled = enable_calendar_feed("stu_1", conn=self.conn)
        self.assertTrue(enabled["is_enabled"])
        self.assertEqual(resolve_user_for_feed_token(enabled["feed_token"], conn=self.conn), "stu_1")

        # Invalid/short tokens fail cleanly
        self.assertIsNone(resolve_user_for_feed_token("", conn=self.conn))
        self.assertIsNone(resolve_user_for_feed_token("short", conn=self.conn))
        self.assertIsNone(resolve_user_for_feed_token("unknown_" + "x" * 30, conn=self.conn))

    def test_migration_022_idempotent(self):
        legacy_conn = sqlite3.connect(":memory:")
        try:
            cur = legacy_conn.cursor()
            _migration_022_calendar_feed_tokens(cur)
            _migration_022_calendar_feed_tokens(cur)
            legacy_conn.commit()
            row = cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='user_calendar_feed_tokens'"
            ).fetchone()
            self.assertIsNotNone(row)
        finally:
            legacy_conn.close()


class TestCalendarFeedOutputAndPrivacy(unittest.TestCase):
    """Verifies RFC 5545 format, stable UIDs, live updates, isolation, and omission of private notes."""

    def setUp(self):
        self.conn = _create_isolated_db()
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO preparation_calendar_events
            (id, student_id, title, event_type, event_date, event_time, company_name, description, priority, completed)
            VALUES
            ('evt_1', 'stu_1', 'Technical Round; Coding, System Design', 'interview', '2026-12-10', '14:30', 'Google', 'SECRET_PREP_NOTE_DO_NOT_LEAK', 'High', 0),
            ('evt_other', 'stu_2', 'Other Student Interview', 'interview', '2026-12-11', '09:00', 'Meta', 'OTHER_SECRET', 'High', 0)
            """
        )
        cur.execute(
            """
            INSERT INTO job_applications
            (id, student_id, company_name, role_title, status, application_date, job_description, notes, deadline_date, is_archived)
            VALUES
            ('app_1', 'stu_1', 'Amazon', 'SDE-1', 'Saved', '2026-12-01', 'SECRET_JD_TEXT', 'SECRET_APP_NOTE_SALARY_ASK', '2026-12-15', 0),
            ('app_arch', 'stu_1', 'OldCo', 'Analyst', 'Closed', '2026-01-01', 'JD', 'NOTE', '2026-12-18', 1)
            """
        )
        cur.execute(
            """
            INSERT INTO application_deadline_reminders
            (id, student_id, source_type, source_id, title, company_name, deadline_date, urgency_level, is_acknowledged)
            VALUES
            ('rem_1', 'stu_1', 'job_application', 'app_1', 'Submit Amazon OA', 'Amazon', '2026-12-14', 'urgent', 0),
            ('rem_ack', 'stu_1', 'job_application', 'app_2', 'Acknowledged Reminder', 'Netflix', '2026-12-16', 'upcoming', 1)
            """
        )
        cur.execute(
            """
            INSERT INTO company_profiles (id, company_name, hiring_tier, drive_date, is_active)
            VALUES
            ('comp_google', 'Google', 'Tier 1', '2026-12-20', 1),
            ('comp_unfollowed', 'UnfollowedCo', 'Tier 2', '2026-12-22', 1)
            """
        )
        cur.execute(
            """
            INSERT INTO user_company_watchlist (student_id, company_id, company_name, notes)
            VALUES ('stu_1', 'comp_google', 'Google', 'SECRET_WATCHLIST_NOTE_REFERRAL')
            """
        )
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_ics_format_stable_uids_privacy_and_updates(self):
        fixed_now = datetime(2026, 12, 3, 10, 0, 0, tzinfo=timezone.utc)
        ics_v1, etag_v1 = build_user_calendar_feed_ics("stu_1", now_dt=fixed_now, conn=self.conn)

        # RFC 5545 structural checks
        self.assertTrue(ics_v1.startswith("BEGIN:VCALENDAR\r\n"))
        self.assertTrue(ics_v1.endswith("END:VCALENDAR\r\n"))
        self.assertIn("VERSION:2.0\r\n", ics_v1)
        self.assertIn("REFRESH-INTERVAL;VALUE=DURATION:PT1H\r\n", ics_v1)
        for line in ics_v1.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)

        # Expected non-archived, unacknowledged, user-scoped events
        uids_v1 = _extract_uids(ics_v1)
        self.assertEqual(
            set(uids_v1),
            {
                "prep-evt_1@ai-campus-placement-agent",
                "app-deadline-app_1@ai-campus-placement-agent",
                "reminder-rem_1@ai-campus-placement-agent",
                "drive-comp_google@ai-campus-placement-agent",
            },
        )
        self.assertNotIn("Other Student Interview", ics_v1)
        self.assertNotIn("OldCo", ics_v1)
        self.assertNotIn("Acknowledged Reminder", ics_v1)
        self.assertNotIn("UnfollowedCo", ics_v1)

        # Strict privacy: no private notes or JD text leaked
        for secret in (
            "SECRET_PREP_NOTE_DO_NOT_LEAK",
            "SECRET_JD_TEXT",
            "SECRET_APP_NOTE_SALARY_ASK",
            "SECRET_WATCHLIST_NOTE_REFERRAL",
            "OTHER_SECRET",
        ):
            self.assertNotIn(secret, ics_v1)

        # Escaping of special ICS characters in summary
        unfolded = ics_v1.replace("\r\n ", "")
        self.assertIn(r"SUMMARY:Technical Round\; Coding\, System Design - Google", unfolded)
        self.assertIn("DTSTART:20261210T143000\r\n", unfolded)
        self.assertIn("DTEND:20261210T153000\r\n", unfolded)

        # Live update reflects immediately in feed and changes ETag while keeping UIDs stable
        self.conn.execute(
            "UPDATE job_applications SET deadline_date = '2026-12-25' WHERE id = 'app_1'"
        )
        self.conn.commit()
        ics_v2, etag_v2 = build_user_calendar_feed_ics("stu_1", now_dt=fixed_now, conn=self.conn)
        self.assertNotEqual(etag_v1, etag_v2)
        self.assertEqual(set(_extract_uids(ics_v1)), set(_extract_uids(ics_v2)))
        self.assertIn("DTSTART;VALUE=DATE:20261225\r\n", ics_v2)


@unittest.skipUnless(HAS_FLASK, "Flask not installed in current Python environment")
class TestCalendarFeedRoutes(unittest.TestCase):
    """End-to-end Flask tests for feed URL, token regeneration revocation, disable, and caching headers."""

    def test_feed_endpoints_headers_revocation_and_disable(self):
        from app import app
        from utils.database import get_db_connection, save_calendar_event

        app.config["TESTING"] = True
        uid = "cal_feed_test_student"
        with get_db_connection() as conn:
            ensure_calendar_feed_tables(conn)
            conn.execute("DELETE FROM user_calendar_feed_tokens WHERE user_id = ?", (uid,))
            conn.execute("DELETE FROM preparation_calendar_events WHERE student_id = ?", (uid,))
            conn.commit()

        save_calendar_event(
            event_id="evt-feed-1",
            student_id=uid,
            title="Microsoft Interview",
            event_type="interview",
            event_date="2026-12-19",
            event_time="10:00",
            company_name="Microsoft",
            description="PRIVATE_ROUTE_NOTE_HIDDEN",
            priority="High",
            completed=False,
        )

        # Anonymous access to token endpoints denied
        with app.test_client() as anon:
            self.assertEqual(anon.get("/api/calendar/feed/status").status_code, 401)
            self.assertEqual(anon.post("/api/calendar/feed/regenerate").status_code, 401)
            self.assertEqual(anon.post("/api/calendar/feed/disable").status_code, 401)

        with app.test_client() as authed:
            with authed.session_transaction() as sess:
                sess["user_id"] = uid

            cal_page = authed.get("/calendar")
            self.assertEqual(cal_page.status_code, 200)
            self.assertIn(b"Personal Calendar Subscription", cal_page.data)

            status_res = authed.get("/api/calendar/feed/status")
            self.assertEqual(status_res.status_code, 200)
            old_path = status_res.get_json()["feed_url"].split("/calendar/feed/")[1]

            # Public feed fetch using secret token (using a fresh unauthenticated client like a phone app)
            with app.test_client() as cal_app:
                feed_res = cal_app.get(f"/calendar/feed/{old_path}")
                self.assertEqual(feed_res.status_code, 200)
                self.assertTrue(feed_res.mimetype.startswith("text/calendar"))
                self.assertIn("max-age=300", feed_res.headers.get("Cache-Control", ""))
                self.assertIn("private", feed_res.headers.get("Cache-Control", ""))
                self.assertIn("noindex", feed_res.headers.get("X-Robots-Tag", ""))
                etag = feed_res.headers.get("ETag")
                self.assertTrue(etag)
                body = feed_res.get_data(as_text=True)
                self.assertIn("Microsoft Interview", body)
                self.assertNotIn("PRIVATE_ROUTE_NOTE_HIDDEN", body)

                # Conditional ETag request returns 304
                cond_res = cal_app.get(f"/calendar/feed/{old_path}", headers={"If-None-Match": etag})
                self.assertEqual(cond_res.status_code, 304)

            # Regenerate token -> old URL immediately stops working
            regen_res = authed.post("/api/calendar/feed/regenerate")
            self.assertEqual(regen_res.status_code, 200)
            new_path = regen_res.get_json()["feed_url"].split("/calendar/feed/")[1]
            self.assertNotEqual(old_path, new_path)

            with app.test_client() as cal_app:
                self.assertEqual(cal_app.get(f"/calendar/feed/{old_path}").status_code, 404)
                self.assertEqual(cal_app.get(f"/calendar/feed/{new_path}").status_code, 200)

            # Disable feed -> new URL immediately stops working
            dis_res = authed.post("/api/calendar/feed/disable")
            self.assertEqual(dis_res.status_code, 200)
            self.assertFalse(dis_res.get_json()["is_enabled"])
            with app.test_client() as cal_app:
                self.assertEqual(cal_app.get(f"/calendar/feed/{new_path}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
