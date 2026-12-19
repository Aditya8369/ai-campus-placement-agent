"""
Tests for Hackathons & Contests Achievement Tracker & Data Export (#2220).

Verifies:
1. Entries (event_name, event_date, role, project_name, result, project_link)
   can be added, edited, and deleted cleanly with owner isolation.
2. Each entry generates suggested resume bullets referencing event, year,
   role, project, and result, with copy buttons rendered in UI.
3. Entries can be filtered by year and result, and pending resume items
   can be marked/toggled cleanly.
4. Entries are included in personal data exports (manifest, streaming JSON,
   and ZIP export) matching student_data_export.schema.json, and purged
   when the student account is deleted.
"""

from __future__ import annotations

import importlib.util
import io
import json
import sqlite3
import sys
import tempfile
import time
import types
import unittest
import zipfile
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None

if not _HAS_FLASK and "flask" not in sys.modules:
    flask_stub = types.ModuleType("flask")
    flask_stub.request = None
    flask_stub.jsonify = lambda *a, **kw: None
    flask_stub.flash = lambda *a, **kw: None
    flask_stub.redirect = lambda *a, **kw: None
    flask_stub.url_for = lambda *a, **kw: ""
    flask_stub.make_response = lambda *a, **kw: None
    flask_stub.render_template = lambda *a, **kw: ""
    flask_stub.session = {}
    sys.modules["flask"] = flask_stub

import config  # noqa: E402
from db.migrations import run_migrations  # noqa: E402
from db.users import create_user, delete_user_account_and_personal_data  # noqa: E402
from utils.export_schema_validator import SCHEMAS_DIR, validate_export_against_schema  # noqa: E402
from utils.hackathon_tracker_service import (  # noqa: E402
    add_hackathon_entry,
    delete_hackathon_entry,
    ensure_hackathon_tracker_schema,
    list_hackathon_entries,
    toggle_hackathon_resume_status,
    update_hackathon_entry,
)
from utils.input_validator import ValidationError  # noqa: E402
from utils.sri_validator import scan_template_content  # noqa: E402
from utils.student_data_exporter import (  # noqa: E402
    build_student_data_export_manifest,
    generate_student_data_zip_package,
    stream_student_data_json_chunks,
)


class TestHackathonTrackerService2220(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "hackathon_test.db"
        config.DATABASE_PATH = str(self._db_path)
        run_migrations(str(self._db_path))
        ensure_hackathon_tracker_schema()

    def tearDown(self) -> None:
        config.DATABASE_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def _temp_conn_factory(self):
        @contextmanager
        def _ctx():
            conn = sqlite3.connect(str(self._db_path))
            conn.row_factory = sqlite3.Row
            try:
                yield conn
            finally:
                conn.close()

        return _ctx

    def test_add_edit_delete_resume_toggle_and_bullets(self) -> None:
        created = add_hackathon_entry(
            "stu_alice",
            {
                "event_name": "Smart India Hackathon",
                "event_date": "2026-02-14",
                "role": "Backend Lead",
                "project_name": "MedQueue AI",
                "result": "winner",
                "project_link": "https://github.com/alice/medqueue",
                "added_to_resume": False,
            },
        )
        self.assertEqual(created["result"], "Winner")
        self.assertEqual(created["event_year"], 2026)
        self.assertFalse(created["added_to_resume"])
        self.assertGreaterEqual(len(created["suggested_bullets"]), 1)
        self.assertIn("Smart India Hackathon", created["suggested_bullets"][0])
        self.assertIn("MedQueue AI", created["suggested_bullets"][0])
        self.assertIn("Winner", created["suggested_bullets"][0])

        # Owner toggle marks entry as added to resume
        toggled = toggle_hackathon_resume_status("stu_alice", created["id"])
        self.assertTrue(toggled["added_to_resume"])

        # Edit regenerates bullets cleanly
        edited = update_hackathon_entry(
            "stu_alice",
            created["id"],
            {
                "result": "Finalist",
                "project_name": "MedQueue Pro",
            },
        )
        self.assertEqual(edited["result"], "Finalist")
        self.assertIn("MedQueue Pro", edited["suggested_bullets"][0])
        self.assertIn("Finalist", edited["suggested_bullets"][0])

        # Other student cannot modify or delete Alice's entry
        with self.assertRaises(KeyError):
            update_hackathon_entry("stu_bob", created["id"], {"result": "Winner"})
        self.assertFalse(delete_hackathon_entry("stu_bob", created["id"]))

        # Owner deletes entry cleanly
        self.assertTrue(delete_hackathon_entry("stu_alice", created["id"]))
        self.assertEqual(list_hackathon_entries("stu_alice")["entries"], [])

    def test_filter_by_year_result_and_resume_pending_count(self) -> None:
        add_hackathon_entry(
            "stu_1",
            {
                "event_name": "HackNITR",
                "event_date": "2025-03-10",
                "role": "Full-Stack Developer",
                "project_name": "RouteSync",
                "result": "Winner",
                "added_to_resume": True,
            },
        )
        add_hackathon_entry(
            "stu_1",
            {
                "event_name": "ETHIndia",
                "event_date": "2026-01-18",
                "role": "Smart Contract Engineer",
                "project_name": "ProofPay",
                "result": "Finalist",
                "added_to_resume": False,
            },
        )
        add_hackathon_entry(
            "stu_1",
            {
                "event_name": "CodeSprint",
                "event_date": "2026-04-05",
                "role": "Solo Contestant",
                "project_name": "GraphSolver",
                "result": "Winner",
                "added_to_resume": False,
            },
        )

        # Summary across all records
        all_res = list_hackathon_entries("stu_1")
        self.assertEqual(all_res["summary"]["total"], 3)
        self.assertEqual(all_res["summary"]["pending_resume_count"], 2)
        self.assertEqual(all_res["summary"]["added_to_resume_count"], 1)
        self.assertEqual(all_res["summary"]["available_years"], [2026, 2025])

        # Filter by year=2026
        yr_2026 = list_hackathon_entries("stu_1", year=2026)
        self.assertEqual({e["event_name"] for e in yr_2026["entries"]}, {"ETHIndia", "CodeSprint"})

        # Filter by result=Winner
        winners = list_hackathon_entries("stu_1", result="Winner")
        self.assertEqual({e["event_name"] for e in winners["entries"]}, {"HackNITR", "CodeSprint"})

        # Combined year + result filter
        yr_winner = list_hackathon_entries("stu_1", year=2026, result="Winner")
        self.assertEqual([e["event_name"] for e in yr_winner["entries"]], ["CodeSprint"])

        # Filter pending resume items
        pending = list_hackathon_entries("stu_1", resume_status="pending")
        self.assertEqual(len(pending["entries"]), 2)
        self.assertTrue(all(not e["added_to_resume"] for e in pending["entries"]))

    def test_validation_sanitizes_html_and_rejects_unsafe_links(self) -> None:
        with self.assertRaises(ValidationError):
            add_hackathon_entry(
                "stu_v",
                {
                    "event_name": "Test Hack",
                    "event_date": "2026-02-30",
                    "role": "Dev",
                    "project_name": "App",
                    "result": "Winner",
                },
            )
        with self.assertRaises(ValidationError):
            add_hackathon_entry(
                "stu_v",
                {
                    "event_name": "Test Hack",
                    "event_date": "2026-02-10",
                    "role": "Dev",
                    "project_name": "App",
                    "result": "Winner",
                    "project_link": "javascript:alert(1)",
                },
            )

        clean = add_hackathon_entry(
            "stu_v",
            {
                "event_name": "<script>alert(1)</script>Campus Hack",
                "event_date": "2026-02-10",
                "role": "<b>Lead</b>",
                "project_name": "SafeApp",
                "result": "Runner-up",
            },
        )
        self.assertNotIn("<script", clean["event_name"].lower())
        self.assertEqual(clean["role"], "Lead")

    def test_included_in_student_data_export_and_purged_on_account_delete(self) -> None:
        create_user("stu_exp", "Export Student", "exp@example.invalid", "hash")
        entry = add_hackathon_entry(
            "stu_exp",
            {
                "event_name": "Flipkart GRiD",
                "event_date": "2026-05-12",
                "role": "ML Engineer",
                "project_name": "VisionShelf",
                "result": "Top 10",
                "project_link": "https://github.com/exp/visionshelf",
            },
        )
        add_hackathon_entry(
            "stu_other",
            {
                "event_name": "Other Hack",
                "event_date": "2026-05-12",
                "role": "Dev",
                "project_name": "OtherProj",
                "result": "Participant",
            },
        )

        # Verify manifest, stream, ZIP, and schema compliance
        schema_path = SCHEMAS_DIR / "student_data_export.schema.json"
        with patch("utils.student_data_exporter.get_db_connection", side_effect=self._temp_conn_factory()):
            manifest = build_student_data_export_manifest("stu_exp")
            self.assertEqual(manifest["summary_counts"]["hackathon_achievements_count"], 1)
            self.assertEqual(len(manifest["hackathon_achievements"]), 1)
            self.assertEqual(manifest["hackathon_achievements"][0]["id"], entry["id"])
            self.assertGreaterEqual(len(manifest["hackathon_achievements"][0]["suggested_bullets"]), 1)
            self.assertEqual(validate_export_against_schema(manifest, schema_path), [])

            streamed = json.loads("".join(stream_student_data_json_chunks("stu_exp")))
            self.assertEqual(len(streamed["hackathon_achievements"]), 1)
            self.assertEqual(validate_export_against_schema(streamed, schema_path), [])

            zip_io = generate_student_data_zip_package("stu_exp")
            with zipfile.ZipFile(io.BytesIO(zip_io.getvalue()), "r") as zf:
                self.assertIn("hackathon_achievements.json", zf.namelist())
                zipped = json.loads(zf.read("hackathon_achievements.json").decode("utf-8"))
                self.assertEqual(len(zipped), 1)
                self.assertEqual(zipped[0]["event_name"], "Flipkart GRiD")

        # Account deletion purges user's hackathon records
        purge = delete_user_account_and_personal_data("stu_exp")
        self.assertGreaterEqual(purge["deleted_counts"].get("hackathon_achievements", 0), 1)
        self.assertEqual(list_hackathon_entries("stu_exp")["entries"], [])

    def test_template_title_sri_and_copy_button_markup(self) -> None:
        html_text = (PROJECT_ROOT / "templates" / "hackathons.html").read_text(encoding="utf-8")
        self.assertIn("Hackathons &amp; Contests Tracker –", html_text)
        self.assertIn("js-copy-bullet-btn", html_text)
        self.assertIn("navigator.clipboard", html_text)
        self.assertIn("Not Yet on Resume", html_text)
        self.assertIn("/api/student/data-export/download", html_text)
        self.assertEqual(scan_template_content(html_text, "hackathons.html"), [])


@unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP hackathon endpoint tests")
class TestHackathonTrackerHTTP2220(unittest.TestCase):
    def setUp(self) -> None:
        from app import app
        from db.migrations import init_db

        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "hackathon_http_test.db"
        config.DATABASE_PATH = str(self._db_path)

        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        app.config["ENFORCE_LOGIN_IN_TESTS"] = True
        app.config["DATABASE_PATH"] = str(self._db_path)
        init_db(str(self._db_path))
        self.client = app.test_client()

    def tearDown(self) -> None:
        config.DATABASE_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def _login(self, uid: str) -> None:
        with self.client.session_transaction() as sess:
            sess["user_id"] = uid
            sess["last_activity"] = time.time()

    def test_crud_filter_and_toggle_http_endpoints(self) -> None:
        self._login("stu_http")
        post_resp = self.client.post(
            "/api/hackathons",
            json={
                "event_name": "SIH 2026",
                "event_date": "2026-03-20",
                "role": "Lead Developer",
                "project_name": "AquaGrid",
                "result": "Winner",
                "project_link": "https://github.com/u/aquagrid",
            },
        )
        self.assertEqual(post_resp.status_code, 201)
        entry_id = post_resp.get_json()["entry"]["id"]

        put_resp = self.client.put(f"/api/hackathons/{entry_id}", json={"result": "Finalist"})
        self.assertEqual(put_resp.status_code, 200)
        self.assertEqual(put_resp.get_json()["entry"]["result"], "Finalist")

        tog_resp = self.client.post(f"/api/hackathons/{entry_id}/toggle-resume", json={})
        self.assertEqual(tog_resp.status_code, 200)
        self.assertTrue(tog_resp.get_json()["entry"]["added_to_resume"])

        page_resp = self.client.get("/hackathons?year=2026&result=Finalist")
        self.assertEqual(page_resp.status_code, 200)
        self.assertIn(b"SIH 2026", page_resp.data)

        del_resp = self.client.delete(f"/api/hackathons/{entry_id}")
        self.assertEqual(del_resp.status_code, 200)


if __name__ == "__main__":
    unittest.main()
