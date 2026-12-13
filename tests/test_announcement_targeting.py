"""Tests for cohort-targeted announcements and audience size preview (#1138)."""

import importlib.util
import sqlite3
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Allow core unit tests to run in environments without python-dotenv installed.
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

HAS_FLASK = importlib.util.find_spec("flask") is not None

if not HAS_FLASK and "utils.database" not in sys.modules:
    db_stub = types.ModuleType("utils.database")
    db_stub.get_db_connection = lambda: sqlite3.connect(":memory:")
    sys.modules["utils.database"] = db_stub

from db.migrations import _migration_022_announcement_audience_filters  # noqa: E402
from utils.announcement_service import (  # noqa: E402
    create_announcement,
    estimate_announcement_audience,
    get_active_announcements,
    get_announcement,
    get_announcement_audit_logs,
    get_available_audience_filters,
    init_announcements_schema,
    update_announcement,
)


def _create_isolated_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    init_announcements_schema(conn)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS student_batch_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL UNIQUE,
            graduation_year INTEGER NOT NULL,
            department TEXT NOT NULL,
            cgpa REAL DEFAULT 0.0,
            placement_status TEXT DEFAULT 'seeking'
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS student_profiles (
            student_id TEXT PRIMARY KEY,
            department TEXT,
            grad_year INTEGER
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            role TEXT DEFAULT 'student',
            is_admin INTEGER DEFAULT 0
        )
        """
    )
    conn.commit()
    return conn


def _seed_sample_cohorts(conn: sqlite3.Connection) -> None:
    cursor = conn.cursor()
    batch_rows = [
        ("stu_cse_26_a", 2026, "Computer Science & Engineering"),
        ("stu_cse_26_b", 2026, "CSE"),
        ("stu_ece_26", 2026, "Electronics & Communication Engineering"),
        ("stu_it_27", 2027, "Information Technology"),
        ("stu_cse_27", 2027, "CSE"),
    ]
    for uid, yr, dept in batch_rows:
        cursor.execute(
            "INSERT INTO student_batch_profiles (user_id, graduation_year, department) VALUES (?, ?, ?)",
            (uid, yr, dept),
        )
        cursor.execute("INSERT INTO users (id, role, is_admin) VALUES (?, 'student', 0)", (uid,))

    # User present only in student_profiles (fallback source)
    cursor.execute(
        "INSERT INTO student_profiles (student_id, department, grad_year) VALUES (?, ?, ?)",
        ("stu_profile_only_26", "IT", 2026),
    )
    cursor.execute("INSERT INTO users (id, role, is_admin) VALUES (?, 'student', 0)", ("stu_profile_only_26",))

    # Registered student without batch/profile cohort and an admin user
    cursor.execute("INSERT INTO users (id, role, is_admin) VALUES (?, 'student', 0)", ("stu_no_profile",))
    cursor.execute("INSERT INTO users (id, role, is_admin) VALUES (?, 'admin', 1)", ("admin_1",))
    conn.commit()


class TestCohortAudienceMatching(unittest.TestCase):
    """Verifies cohort filtering rules and backwards compatibility with untargeted announcements."""

    def setUp(self):
        self.conn = _create_isolated_db()
        _seed_sample_cohorts(self.conn)
        self.now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        self.start = self.now - timedelta(hours=1)
        self.end = self.now + timedelta(hours=3)

    def tearDown(self):
        self.conn.close()

    def test_untargeted_announcement_visible_to_everyone(self):
        ann = create_announcement(
            admin_id="admin_1",
            text="Campus portal maintenance tonight.",
            severity="info",
            start_time=self.start,
            end_time=self.end,
            conn=self.conn,
        )
        self.assertFalse(ann["is_targeted"])
        self.assertEqual(ann["target_grad_years"], [])
        self.assertEqual(ann["target_branches"], [])

        for uid in (None, "stu_no_profile", "stu_cse_26_a", "stu_ece_26", "stu_it_27", "stu_profile_only_26"):
            active = get_active_announcements(user_id=uid, now_dt=self.now, conn=self.conn)
            self.assertEqual([a["id"] for a in active], [ann["id"]], f"Expected visible to {uid}")

    def test_target_by_graduation_year_only(self):
        ann = create_announcement(
            admin_id="admin_1",
            text="2026 Batch orientation tomorrow.",
            start_time=self.start,
            end_time=self.end,
            target_grad_years=[2026],
            conn=self.conn,
        )
        self.assertTrue(ann["is_targeted"])
        self.assertEqual(ann["target_grad_years"], [2026])

        # Matching 2026 students (from both student_batch_profiles and student_profiles)
        for uid in ("stu_cse_26_a", "stu_ece_26", "stu_profile_only_26"):
            active = get_active_announcements(user_id=uid, now_dt=self.now, conn=self.conn)
            self.assertEqual([a["id"] for a in active], [ann["id"]], f"Expected 2026 user {uid} to match")

        # Non-matching batch, no profile, and anonymous
        for uid in (None, "stu_no_profile", "stu_it_27", "stu_cse_27"):
            active = get_active_announcements(user_id=uid, now_dt=self.now, conn=self.conn)
            self.assertEqual(active, [], f"Expected {uid} to be excluded")

    def test_target_by_branch_matches_case_and_canonical_aliases(self):
        ann = create_announcement(
            admin_id="admin_1",
            text="CSE coding challenge live now.",
            start_time=self.start,
            end_time=self.end,
            target_branches=["cse"],
            conn=self.conn,
        )
        # Matches both canonical "Computer Science & Engineering" and "CSE" across years
        for uid in ("stu_cse_26_a", "stu_cse_26_b", "stu_cse_27"):
            active = get_active_announcements(user_id=uid, now_dt=self.now, conn=self.conn)
            self.assertEqual([a["id"] for a in active], [ann["id"]], f"Expected {uid} to match CSE")

        for uid in ("stu_ece_26", "stu_it_27", "stu_profile_only_26", "stu_no_profile", None):
            active = get_active_announcements(user_id=uid, now_dt=self.now, conn=self.conn)
            self.assertEqual(active, [], f"Expected {uid} not to match CSE")

    def test_target_combined_years_and_branches_logic(self):
        ann = create_announcement(
            admin_id="admin_1",
            text="Eligible drive for 2026 CSE & IT.",
            start_time=self.start,
            end_time=self.end,
            target_grad_years="2026",
            target_branches="Computer Science & Engineering, IT",
            conn=self.conn,
        )
        # Must satisfy BOTH year 2026 AND (CSE or IT)
        for uid in ("stu_cse_26_a", "stu_cse_26_b", "stu_profile_only_26"):
            active = get_active_announcements(user_id=uid, now_dt=self.now, conn=self.conn)
            self.assertEqual([a["id"] for a in active], [ann["id"]], f"Expected {uid} to match")

        # 2026 ECE fails branch; 2027 CSE/IT fail graduation year
        for uid in ("stu_ece_26", "stu_cse_27", "stu_it_27", "stu_no_profile", None):
            active = get_active_announcements(user_id=uid, now_dt=self.now, conn=self.conn)
            self.assertEqual(active, [], f"Expected {uid} to be excluded")

    def test_update_announcement_preserves_updates_and_clears_filters(self):
        ann = create_announcement(
            admin_id="admin_1",
            text="Initial targeted notice",
            start_time=self.start,
            end_time=self.end,
            target_grad_years=[2026],
            target_branches=["CSE"],
            conn=self.conn,
        )

        # Updating only text preserves target filters
        updated_text_only = update_announcement(
            admin_id="admin_1",
            announcement_id=ann["id"],
            text="Updated targeted notice",
            conn=self.conn,
        )
        self.assertEqual(updated_text_only["target_grad_years"], [2026])
        self.assertEqual(updated_text_only["target_branches"], ["CSE"])

        # Clearing filters resets to untargeted (visible to all)
        cleared = update_announcement(
            admin_id="admin_1",
            announcement_id=ann["id"],
            target_grad_years=[],
            target_branches=[],
            conn=self.conn,
        )
        self.assertFalse(cleared["is_targeted"])
        self.assertEqual(cleared["target_grad_years"], [])
        self.assertEqual(cleared["target_branches"], [])
        active_for_ece = get_active_announcements(user_id="stu_ece_26", now_dt=self.now, conn=self.conn)
        self.assertEqual(len(active_for_ece), 1)

        logs = get_announcement_audit_logs(announcement_id=ann["id"], conn=self.conn)
        self.assertGreaterEqual(len(logs), 3)

    def test_invalid_audience_filters_rejected(self):
        with self.assertRaises(ValueError):
            create_announcement(
                admin_id="admin_1",
                text="Bad year",
                start_time=self.start,
                end_time=self.end,
                target_grad_years=["not-a-year"],
                conn=self.conn,
            )
        with self.assertRaises(ValueError):
            create_announcement(
                admin_id="admin_1",
                text="Year out of range",
                start_time=self.start,
                end_time=self.end,
                target_grad_years=[1985],
                conn=self.conn,
            )
        with self.assertRaises(ValueError):
            create_announcement(
                admin_id="admin_1",
                text="Bad branch",
                start_time=self.start,
                end_time=self.end,
                target_branches=["<script>CSE</script>"],
                conn=self.conn,
            )


class TestAudienceSizePreviewAndMigration(unittest.TestCase):
    """Verifies audience preview estimation and backward-compatible schema migration."""

    def setUp(self):
        self.conn = _create_isolated_db()
        _seed_sample_cohorts(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_estimate_audience_counts_accurately(self):
        # Untargeted reaches all 7 non-admin users (5 batch + 1 profile-only + 1 unprofiled)
        all_preview = estimate_announcement_audience(conn=self.conn)
        self.assertFalse(all_preview["is_targeted"])
        self.assertEqual(all_preview["total_profiles"], 6)
        self.assertEqual(all_preview["total_users"], 7)
        self.assertEqual(all_preview["estimated_count"], 7)

        # Year 2026 only -> stu_cse_26_a, stu_cse_26_b, stu_ece_26, stu_profile_only_26 = 4
        y26 = estimate_announcement_audience(target_grad_years=[2026], conn=self.conn)
        self.assertTrue(y26["is_targeted"])
        self.assertEqual(y26["estimated_count"], 4)

        # Branch CSE across all years -> stu_cse_26_a, stu_cse_26_b, stu_cse_27 = 3
        cse = estimate_announcement_audience(target_branches=["CSE"], conn=self.conn)
        self.assertEqual(cse["estimated_count"], 3)

        # Combined 2026 + CSE -> stu_cse_26_a, stu_cse_26_b = 2
        y26_cse = estimate_announcement_audience(
            target_grad_years=[2026],
            target_branches=["CSE"],
            conn=self.conn,
        )
        self.assertEqual(y26_cse["estimated_count"], 2)

        # Zero match cohort -> 0
        none_match = estimate_announcement_audience(
            target_grad_years=[2030],
            target_branches=["Mechanical"],
            conn=self.conn,
        )
        self.assertEqual(none_match["estimated_count"], 0)

    def test_get_available_audience_filters(self):
        opts = get_available_audience_filters(conn=self.conn)
        self.assertEqual(opts["grad_years"], [2027, 2026])
        self.assertIn("CSE", opts["branches"])
        self.assertIn("Information Technology", opts["branches"])

    def test_migration_022_upgrades_legacy_table_idempotently(self):
        legacy_conn = sqlite3.connect(":memory:")
        try:
            cur = legacy_conn.cursor()
            cur.execute(
                """
                CREATE TABLE announcements (
                    id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    severity TEXT NOT NULL DEFAULT 'info',
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    link_url TEXT,
                    link_label TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_by TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cur.execute(
                """
                INSERT INTO announcements (id, text, severity, start_time, end_time, is_active, created_by)
                VALUES ('ann_legacy', 'Existing broadcast', 'info', '2026-01-01T00:00:00Z', '2026-12-31T23:59:59Z', 1, 'admin')
                """
            )
            _migration_022_announcement_audience_filters(cur)
            _migration_022_announcement_audience_filters(cur)
            legacy_conn.commit()

            ann = get_announcement("ann_legacy", conn=legacy_conn)
            self.assertIsNotNone(ann)
            self.assertFalse(ann["is_targeted"])
            self.assertEqual(ann["target_grad_years"], [])
            self.assertEqual(ann["target_branches"], [])
        finally:
            legacy_conn.close()


@unittest.skipUnless(HAS_FLASK, "Flask not installed in current Python environment")
class TestAnnouncementTargetingRoutes(unittest.TestCase):
    """End-to-end Flask route tests for admin preview, targeted create, and student visibility."""

    def test_admin_preview_create_and_filtered_active_endpoints(self):
        from app import app
        from utils.database import get_db_connection

        app.config["TESTING"] = True
        conn = get_db_connection()
        try:
            init_announcements_schema(conn)
            cur = conn.cursor()
            cur.execute("DELETE FROM announcement_dismissals")
            cur.execute("DELETE FROM announcement_audit_logs")
            cur.execute("DELETE FROM announcements")
            cur.execute(
                "INSERT OR REPLACE INTO student_profiles (student_id, department, grad_year) VALUES (?, ?, ?)",
                ("route_stu_cse_26", "CSE", 2026),
            )
            cur.execute(
                "INSERT OR REPLACE INTO student_profiles (student_id, department, grad_year) VALUES (?, ?, ?)",
                ("route_stu_ece_27", "ECE", 2027),
            )
            conn.commit()
        finally:
            conn.close()

        now = datetime.now(timezone.utc)
        start_str = (now - timedelta(hours=1)).isoformat()
        end_str = (now + timedelta(hours=2)).isoformat()

        with patch("utils.announcement_service._get_external_batch_db_connection", return_value=None):
            with app.test_client() as client:
                # Non-admin denied on preview
                denied = client.post("/api/admin/announcements/audience-preview", json={"target_grad_years": [2026]})
                self.assertEqual(denied.status_code, 403)

                with client.session_transaction() as sess:
                    sess["user_id"] = "admin_route_user"
                    sess["is_admin"] = True
                    sess["user_role"] = "admin"

                # Preview count for 2026 + CSE
                preview_resp = client.post(
                    "/api/admin/announcements/audience-preview",
                    json={"target_grad_years": [2026], "target_branches": ["CSE"]},
                )
                self.assertEqual(preview_resp.status_code, 200)
                preview_json = preview_resp.get_json()
                self.assertTrue(preview_json["success"])
                self.assertGreaterEqual(preview_json["estimated_count"], 1)

                # Create one targeted announcement and one untargeted announcement
                res_targeted = client.post(
                    "/api/admin/announcements",
                    json={
                        "text": "2026 CSE placement briefing",
                        "severity": "warning",
                        "start_time": start_str,
                        "end_time": end_str,
                        "target_grad_years": [2026],
                        "target_branches": ["CSE"],
                    },
                )
                self.assertEqual(res_targeted.status_code, 201)
                targeted_id = res_targeted.get_json()["announcement"]["id"]

                res_general = client.post(
                    "/api/admin/announcements",
                    json={
                        "text": "General campus holiday notice",
                        "severity": "info",
                        "start_time": start_str,
                        "end_time": end_str,
                    },
                )
                self.assertEqual(res_general.status_code, 201)
                general_id = res_general.get_json()["announcement"]["id"]

            # Matching student sees BOTH targeted + untargeted
            with app.test_client() as stu_cse:
                with stu_cse.session_transaction() as sess:
                    sess["user_id"] = "route_stu_cse_26"
                    sess["is_admin"] = False
                resp = stu_cse.get("/api/announcements/active")
                self.assertEqual(resp.status_code, 200)
                ids = {a["id"] for a in resp.get_json()["announcements"]}
                self.assertIn(targeted_id, ids)
                self.assertIn(general_id, ids)

            # Non-matching student sees ONLY untargeted
            with app.test_client() as stu_ece:
                with stu_ece.session_transaction() as sess:
                    sess["user_id"] = "route_stu_ece_27"
                    sess["is_admin"] = False
                resp = stu_ece.get("/api/announcements/active")
                self.assertEqual(resp.status_code, 200)
                ids = {a["id"] for a in resp.get_json()["announcements"]}
                self.assertNotIn(targeted_id, ids)
                self.assertIn(general_id, ids)


if __name__ == "__main__":
    unittest.main()
