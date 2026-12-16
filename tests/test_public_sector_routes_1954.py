"""
Tests for Public-Sector Exam Routes Overview & Checklist (#1954):
- Curated dataset covers PSU (GATE), SSC, and Bank exams with stages, eligibility, subjects
- Includes last-reviewed date, official source links, and official-notifications source-of-truth note
- Per-student & session preparation checklist persistence without altering existing placement flows
- Template, JS, blueprint, and navigation wiring checks
"""

import json
import os
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class TestPublicSectorRoutesDataAndPersistence(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "public_sector_test.db")
        self.conn = sqlite3.connect(self.db_path)

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_curated_data_covers_psu_ssc_bank_with_stages_eligibility_subjects_and_sources(self) -> None:
        from utils.public_sector_routes import DATA_FILE_PATH, load_public_sector_routes

        self.assertTrue(DATA_FILE_PATH.exists())
        guide = load_public_sector_routes()

        # Last reviewed date in YYYY-MM-DD format
        self.assertRegex(guide["last_reviewed"], r"^\d{4}-\d{2}-\d{2}$")

        # Source-of-truth disclaimer mentions official notifications
        notice_lower = guide["source_of_truth_notice"].lower()
        self.assertIn("official", notice_lower)
        self.assertIn("notification", notice_lower)
        self.assertIn("source of truth", notice_lower)

        routes = guide["routes"]
        route_ids = {r["id"] for r in routes}
        self.assertEqual(route_ids, {"psu-gate", "ssc", "bank-exams"})

        for route in routes:
            self.assertTrue(route["name"])
            self.assertGreaterEqual(len(route["stages"]), 3)
            for stage in route["stages"]:
                self.assertTrue(stage.get("stage"))
                self.assertTrue(stage.get("details"))

            elig = route["eligibility"]
            self.assertIsInstance(elig, dict)
            self.assertTrue(elig.get("degree"))
            self.assertTrue(elig.get("minimum_marks"))
            self.assertTrue(elig.get("age_limit"))

            self.assertGreaterEqual(len(route["subjects"]), 3)
            self.assertGreaterEqual(len(route["checklist"]), 3)
            for item in route["checklist"]:
                self.assertTrue(item.get("id"))
                self.assertTrue(item.get("label"))

            self.assertGreaterEqual(len(route["official_sources"]), 2)
            for src in route["official_sources"]:
                self.assertTrue(src.get("title"))
                self.assertTrue(str(src.get("url", "")).startswith("https://"))

    def test_invalid_dataset_raises_clear_error(self) -> None:
        from utils.public_sector_routes import PublicSectorRoutesError, load_public_sector_routes

        bad_path = Path(self._tmpdir.name) / "bad_routes.json"
        bad_path.write_text(json.dumps({"last_reviewed": "2026-12-15"}), encoding="utf-8")
        with self.assertRaises(PublicSectorRoutesError):
            load_public_sector_routes(data_path=bad_path)

    def test_per_student_and_session_checklist_persistence_and_isolation(self) -> None:
        from utils.public_sector_routes import (
            PublicSectorRoutesError,
            get_student_public_sector_state,
            toggle_public_sector_checklist_item,
        )

        # Starts empty for student A
        initial = get_student_public_sector_state(student_id="stu_a", conn=self.conn)
        self.assertEqual(initial["summary"]["completed_count"], 0)
        self.assertEqual(initial["checked_item_ids"], [])

        # Check a PSU item and an SSC item for student A
        res1 = toggle_public_sector_checklist_item("psu-1", completed=True, student_id="stu_a", conn=self.conn)
        self.assertTrue(res1["completed"])
        self.assertTrue(res1["persisted_to_db"])

        res2 = toggle_public_sector_checklist_item("ssc-2", completed=True, student_id="stu_a", conn=self.conn)
        self.assertEqual(res2["state"]["summary"]["completed_count"], 2)

        # Reload with fresh SQLite connection to confirm persistence + account isolation
        fresh_conn = sqlite3.connect(self.db_path)
        try:
            loaded_a = get_student_public_sector_state(student_id="stu_a", conn=fresh_conn)
            self.assertEqual(loaded_a["checked_item_ids"], ["psu-1", "ssc-2"])
            psu_route = next(r for r in loaded_a["routes"] if r["id"] == "psu-gate")
            self.assertEqual(psu_route["completed_count"], 1)

            loaded_b = get_student_public_sector_state(student_id="stu_b", conn=fresh_conn)
            self.assertEqual(loaded_b["summary"]["completed_count"], 0)
        finally:
            fresh_conn.close()

        # Unknown item rejected
        with self.assertRaises(PublicSectorRoutesError) as ctx:
            toggle_public_sector_checklist_item("unknown-item-99", student_id="stu_a", conn=self.conn)
        self.assertEqual(ctx.exception.status_code, 400)

        # Session fallback works when student_id is absent
        session_store = {}
        sess_res = toggle_public_sector_checklist_item("bank-1", student_id=None, session_store=session_store)
        self.assertTrue(sess_res["completed"])
        self.assertFalse(sess_res["persisted_to_db"])
        self.assertEqual(
            get_student_public_sector_state(student_id=None, session_store=session_store)["checked_item_ids"],
            ["bank-1"],
        )


class TestPublicSectorRoutesUIAndWiring(unittest.TestCase):
    def test_template_js_blueprint_and_nav_wiring(self) -> None:
        template_html = (REPO_ROOT / "templates" / "public_sector_routes.html").read_text(encoding="utf-8")
        js_src = (REPO_ROOT / "static" / "js" / "public_sector_routes.js").read_text(encoding="utf-8")
        bp_src = (REPO_ROOT / "blueprints" / "public_sector_routes.py").read_text(encoding="utf-8")
        init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")

        self.assertIn("Last reviewed: {{ guide.last_reviewed }}", template_html)
        self.assertIn("officialSourceTruthNotice", template_html)
        self.assertIn("ps-checklist-checkbox", template_html)
        self.assertIn("Selection Stages", template_html)
        self.assertIn("Eligibility Overview", template_html)
        self.assertIn("Typical Subjects", template_html)
        self.assertIn('target="_blank" rel="noopener noreferrer"', template_html)
        self.assertIn("public_sector_routes.js", template_html)

        self.assertIn("/api/public-sector-routes/checklist", js_src)
        self.assertIn("ps-checklist-checkbox", js_src)

        self.assertIn("/public-sector-routes", bp_src)
        self.assertIn("/api/public-sector-routes", bp_src)
        self.assertIn("/api/public-sector-routes/checklist", bp_src)

        self.assertIn("public_sector_routes_bp", init_src)
        self.assertIn("public_sector_routes_page", init_src)
        self.assertIn("/public-sector-routes", index_html)


if __name__ == "__main__":
    unittest.main()
