"""
Unit and integration tests for Tracker & Calendar Overlap/Gap Detection (#1221).
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow running pure-Python tests cleanly in environments without python-dotenv.
if "dotenv" not in sys.modules:
    try:
        import dotenv  # type: ignore  # noqa: F401
    except ImportError:
        stub_dotenv = types.ModuleType("dotenv")
        stub_dotenv.load_dotenv = lambda *args, **kwargs: False
        sys.modules["dotenv"] = stub_dotenv

try:
    import flask  # type: ignore  # noqa: F401
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

try:
    import jinja2  # type: ignore
    from bs4 import BeautifulSoup  # type: ignore
    HAS_TEMPLATE_DEPS = True
except ImportError:
    HAS_TEMPLATE_DEPS = False

from db.migrations import (
    _migration_001_core_schema,
    _migration_003_tracker_and_events,
    _migration_022_schedule_conflicts,
)
from utils.schedule_conflict_service import (
    acknowledge_schedule_conflict,
    compute_utc_window,
    detect_schedule_conflicts,
    get_student_schedule_conflicts,
    parse_timestamp_to_utc,
)


class TestOverlapGapAndTimezoneDetection(unittest.TestCase):
    """Tests overlap math, configurable gap threshold, and UTC timezone normalization."""

    def test_detects_direct_overlap_and_names_both_events(self) -> None:
        events = [
            {
                "item_key": "calendar:evt-1",
                "source": "calendar",
                "title": "Google Technical Round",
                "category": "interview",
                "url": "/calendar?month=2026-12#cal-evt-1",
                "start_utc": "2026-12-10T10:00:00Z",
                "end_utc": "2026-12-10T11:00:00Z",
            },
            {
                "item_key": "tracker:app-2",
                "source": "tracker",
                "title": "Microsoft - SDE-1 (Assessment)",
                "category": "assessment",
                "url": "/applications?search=Microsoft#row-app-2",
                "start_utc": "2026-12-10T10:30:00Z",
                "end_utc": "2026-12-10T11:30:00Z",
            },
        ]
        conflicts = detect_schedule_conflicts(events, min_gap_minutes=60)
        self.assertEqual(len(conflicts), 1)
        c = conflicts[0]
        self.assertEqual(c["conflict_type"], "overlap")
        self.assertEqual(c["overlap_minutes"], 30)
        self.assertIn("Google Technical Round", c["summary"])
        self.assertIn("Microsoft - SDE-1", c["summary"])

    def test_configurable_gap_buffer_flags_tight_transitions_and_respects_custom_gap(self) -> None:
        events = [
            {
                "item_key": "calendar:evt-a",
                "source": "calendar",
                "title": "Campus Drive PPT",
                "category": "drive",
                "url": "/calendar#cal-evt-a",
                "start_utc": "2026-12-11T09:00:00Z",
                "end_utc": "2026-12-11T10:00:00Z",
            },
            {
                "item_key": "calendar:evt-b",
                "source": "calendar",
                "title": "OA Coding Round",
                "category": "assessment",
                "url": "/calendar#cal-evt-b",
                "start_utc": "2026-12-11T10:25:00Z",
                "end_utc": "2026-12-11T11:25:00Z",
            },
        ]
        # Default 60-min buffer flags the 25-min gap
        default_conflicts = detect_schedule_conflicts(events, min_gap_minutes=60)
        self.assertEqual(len(default_conflicts), 1)
        self.assertEqual(default_conflicts[0]["conflict_type"], "too_close")
        self.assertEqual(default_conflicts[0]["gap_minutes"], 25)

        # Lowering buffer to 20 min clears the warning
        relaxed_conflicts = detect_schedule_conflicts(events, min_gap_minutes=20)
        self.assertEqual(relaxed_conflicts, [])

        # Exact 60-min gap should not warn for 60-min buffer
        exact_events = [events[0], {**events[1], "start_utc": "2026-12-11T11:00:00Z", "end_utc": "2026-12-11T12:00:00Z"}]
        self.assertEqual(detect_schedule_conflicts(exact_events, min_gap_minutes=60), [])

    def test_different_timezones_collide_accurately_using_stored_utc(self) -> None:
        # IST 14:30 (+05:30) == 09:00Z..10:00Z
        ist_start, ist_end = compute_utc_window(
            event_date="2026-12-12",
            event_time="14:30",
            duration_minutes=60,
            source_timezone="Asia/Kolkata",
        )
        # US Eastern EST 04:30 (-05:00 in Dec) == 09:30Z..10:30Z
        est_start, est_end = compute_utc_window(
            event_date="2026-12-12",
            event_time="04:30",
            duration_minutes=60,
            source_timezone="America/New_York",
        )
        self.assertEqual(ist_start, "2026-12-12T09:00:00Z")
        self.assertEqual(est_start, "2026-12-12T09:30:00Z")

        conflicts = detect_schedule_conflicts(
            [
                {
                    "item_key": "calendar:ist",
                    "source": "calendar",
                    "title": "Bangalore Drive Interview",
                    "category": "interview",
                    "url": "/calendar#cal-evt-ist",
                    "start_utc": ist_start,
                    "end_utc": ist_end,
                },
                {
                    "item_key": "calendar:est",
                    "source": "calendar",
                    "title": "US Remote Phone Screen",
                    "category": "interview",
                    "url": "/calendar#cal-evt-est",
                    "start_utc": est_start,
                    "end_utc": est_end,
                },
            ]
        )
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["conflict_type"], "overlap")
        self.assertEqual(conflicts[0]["overlap_minutes"], 30)

        # Date-only deadlines without time must not fabricate midnight overlaps
        self.assertIsNone(parse_timestamp_to_utc("2026-12-12"))


class TestScheduleConflictsDBAndAcknowledgement(unittest.TestCase):
    """Tests cross-table calendar + tracker conflict loading and persistent acknowledgements."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "conflicts_test.db")
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        cur = self.conn.cursor()
        _migration_001_core_schema(cur)
        _migration_003_tracker_and_events(cur)
        _migration_022_schedule_conflicts(cur)
        # Verify migration idempotency
        _migration_022_schedule_conflicts(cur)
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_cross_source_conflicts_and_acknowledged_conflicts_stay_hidden(self) -> None:
        sid = "student_conflict_1"
        cur = self.conn.cursor()

        # Calendar interview stored in UTC (10:00Z - 11:00Z) via IST 15:30
        s_utc, e_utc = compute_utc_window(
            event_date="2026-12-15",
            event_time="15:30",
            duration_minutes=60,
            source_timezone="Asia/Kolkata",
        )
        cur.execute(
            """
            INSERT INTO preparation_calendar_events (
                id, student_id, title, event_type, event_date, event_time,
                company_name, start_at_utc, end_at_utc, duration_minutes, source_timezone
            ) VALUES ('evt-cal-1', ?, 'Amazon Round 1', 'interview', '2026-12-15', '15:30',
                      'Amazon', ?, ?, 60, 'Asia/Kolkata')
            """,
            (sid, s_utc, e_utc),
        )

        # Tracker assessment starting 20 min after Amazon Round 1 ends (11:20Z -> < 60 min gap!)
        cur.execute(
            """
            INSERT INTO job_applications (
                id, student_id, company_name, role_title, status, application_date,
                deadline_date, scheduled_at_utc, duration_minutes
            ) VALUES ('app-trk-1', ?, 'Flipkart', 'SDE-1', 'Assessment', '2026-12-01',
                      '2026-12-15', '2026-12-15T11:20:00Z', 60)
            """,
            (sid,),
        )
        self.conn.commit()

        summary = get_student_schedule_conflicts(sid, min_gap_minutes=60, conn=self.conn)
        self.assertEqual(summary["conflict_count"], 1)
        conflict = summary["conflicts"][0]
        self.assertEqual(conflict["conflict_type"], "too_close")
        self.assertEqual(conflict["gap_minutes"], 20)
        self.assertIn("Amazon Round 1", conflict["summary"])
        self.assertIn("Flipkart - SDE-1", conflict["summary"])

        # Acknowledge the conflict
        acknowledge_schedule_conflict(
            sid,
            conflict["conflict_key"],
            event_a_key=conflict["event_a"]["item_key"],
            event_b_key=conflict["event_b"]["item_key"],
            conn=self.conn,
        )

        # Acknowledged conflict stays hidden by default
        after_ack = get_student_schedule_conflicts(sid, min_gap_minutes=60, conn=self.conn)
        self.assertEqual(after_ack["conflict_count"], 0)
        self.assertEqual(after_ack["conflicts"], [])

        # Still inspectable when explicitly requesting include_acknowledged=True
        with_ack = get_student_schedule_conflicts(
            sid, min_gap_minutes=60, include_acknowledged=True, conn=self.conn
        )
        self.assertEqual(with_ack["conflict_count"], 1)
        self.assertTrue(with_ack["conflicts"][0]["acknowledged"])


@unittest.skipUnless(HAS_TEMPLATE_DEPS, "jinja2 and bs4 required for banner template check")
class TestScheduleConflictBannerTemplate(unittest.TestCase):
    """Verifies shared warning banner renders badge, links, and acknowledge button."""

    def test_banner_renders_links_badge_and_acknowledge_button(self) -> None:
        raw_html = (PROJECT_ROOT / "templates" / "_schedule_conflicts_banner.html").read_text(encoding="utf-8")
        sample_conflicts = detect_schedule_conflicts(
            [
                {
                    "item_key": "calendar:e1",
                    "source": "calendar",
                    "title": "Stripe Interview",
                    "category": "interview",
                    "url": "/calendar?month=2026-12#cal-evt-e1",
                    "start_utc": "2026-12-20T09:00:00Z",
                    "end_utc": "2026-12-20T10:00:00Z",
                },
                {
                    "item_key": "tracker:a2",
                    "source": "tracker",
                    "title": "Razorpay - Backend (Assessment)",
                    "category": "assessment",
                    "url": "/applications?search=Razorpay#row-a2",
                    "start_utc": "2026-12-20T09:45:00Z",
                    "end_utc": "2026-12-20T10:45:00Z",
                },
            ]
        )
        env = jinja2.Environment(autoescape=True)
        rendered = env.from_string(raw_html).render(
            schedule_conflicts={
                "min_gap_minutes": 60,
                "conflict_count": len(sample_conflicts),
                "conflicts": sample_conflicts,
            }
        )
        soup = BeautifulSoup(rendered, "html.parser")
        self.assertIsNotNone(soup.find(id="scheduleConflictsBadge"))
        links = [a["href"] for a in soup.find_all("a", href=True)]
        self.assertIn("/calendar?month=2026-12#cal-evt-e1", links)
        self.assertIn("/applications?search=Razorpay#row-a2", links)
        self.assertIsNotNone(soup.find("button", class_="btn-ack-conflict"))


@unittest.skipUnless(HAS_FLASK, "Flask is required for route integration tests")
class TestScheduleConflictRoutes(unittest.TestCase):
    """Tests /api/schedule/conflicts and /api/schedule/conflicts/acknowledge endpoints."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "conflict_routes.db")

        import utils.database as db_mod
        from routes.tracker import tracker_bp

        self._orig_db_path = db_mod.DATABASE_PATH
        db_mod.DATABASE_PATH = self.db_path
        db_mod.init_database()

        self.app = flask.Flask(__name__)
        self.app.secret_key = "test-secret"
        self.app.register_blueprint(tracker_bp)
        self.client = self.app.test_client()

        db_mod.save_calendar_event(
            event_id="route-evt-1",
            student_id="default_student",
            title="Interview A",
            event_type="interview",
            event_date="2026-12-18",
            event_time="10:00",
            company_name="Acme",
            duration_minutes=60,
            source_timezone="UTC",
        )
        db_mod.save_calendar_event(
            event_id="route-evt-2",
            student_id="default_student",
            title="Drive B",
            event_type="drive",
            event_date="2026-12-18",
            event_time="10:30",
            company_name="Beta",
            duration_minutes=60,
            source_timezone="UTC",
        )

    def tearDown(self) -> None:
        import utils.database as db_mod
        db_mod.DATABASE_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def test_api_lists_and_acknowledges_conflicts(self) -> None:
        res = self.client.get("/api/schedule/conflicts?gap_minutes=60")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["conflict_count"], 1)
        ckey = data["conflicts"][0]["conflict_key"]

        ack = self.client.post(
            "/api/schedule/conflicts/acknowledge",
            json={"conflict_key": ckey},
        )
        self.assertEqual(ack.status_code, 200)
        self.assertEqual(ack.get_json()["conflict_count"], 0)


if __name__ == "__main__":
    unittest.main()
