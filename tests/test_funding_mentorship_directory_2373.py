"""
Tests for Funding & Mentorship Programmes Directory (#2373).
"""

from datetime import date
from pathlib import Path
import tempfile
import unittest

from utils.application_tracker import list_applications
from utils.funding_mentorship_service import (
    add_programme_deadline_to_tracker,
    filter_programmes,
    load_programmes_catalog,
    toggle_programme_bookmark,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

try:
    from jinja2 import Environment

    _HAS_JINJA2 = True
except Exception:
    _HAS_JINJA2 = False

try:
    from app import app

    _HAS_FLASK_APP = True
except Exception as exc:
    _HAS_FLASK_APP = False
    _FLASK_ERR = str(exc)


class TestFundingMentorshipDirectoryService(unittest.TestCase):
    def test_catalog_has_at_least_25_programmes_last_reviewed_and_official_links(self):
        catalog = load_programmes_catalog()
        self.assertTrue(catalog["last_reviewed"])
        self.assertGreaterEqual(len(catalog["programmes"]), 25)

        seen_ids = set()
        for p in catalog["programmes"]:
            self.assertNotIn(p["id"], seen_ids)
            seen_ids.add(p["id"])
            self.assertTrue(str(p["name"]).strip())
            self.assertTrue(str(p["eligibility"]).strip())
            self.assertTrue(str(p["benefits"]).strip())
            self.assertTrue(str(p["deadline"]).strip())
            self.assertTrue(str(p["official_url"]).startswith("https://"))
            self.assertTrue(str(p["last_reviewed"]).strip())

    def test_expired_hidden_by_default_and_filters_combine_cleanly(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/funding_dir.db"
            ref_day = date(2026, 12, 20)

            default_view = filter_programmes(
                student_id="alice",
                reference_date=ref_day,
                db_path=db_path,
            )
            self.assertGreater(default_view["expired_hidden_count"], 0)
            self.assertGreaterEqual(default_view["visible_count"], 25)
            self.assertTrue(all(not p["is_expired"] for p in default_view["programmes"]))

            with_expired = filter_programmes(
                student_id="alice",
                include_expired=True,
                reference_date=ref_day,
                db_path=db_path,
            )
            self.assertGreater(with_expired["visible_count"], default_view["visible_count"])
            self.assertTrue(any(p["is_expired"] for p in with_expired["programmes"]))

            # Combined filter: 2nd Year + women_non_binary + CS/IT + within_30_days
            combined = filter_programmes(
                student_id="alice",
                year="2nd Year",
                gender_focus="women_non_binary",
                branch="CS/IT",
                deadline_window="within_30_days",
                reference_date=ref_day,
                db_path=db_path,
            )
            self.assertGreater(combined["visible_count"], 0)
            for item in combined["programmes"]:
                self.assertIn("2nd Year", item["eligible_years"])
                self.assertEqual(item["gender_focus"], "women_non_binary")
                self.assertTrue(
                    "CS/IT" in item["branches"] or "All Branches" in item["branches"]
                )
                self.assertGreaterEqual(item["days_remaining"], 0)
                self.assertLessEqual(item["days_remaining"], 30)

            with self.assertRaises(ValueError):
                filter_programmes(deadline_window="invalid_window", db_path=db_path)

    def test_bookmarks_persist_and_deadlines_add_to_tracker(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/funding_tracker.db"
            ref_day = date(2026, 12, 20)

            # 1. Bookmark toggles and persists per student
            t1 = toggle_programme_bookmark("alice", "prog-01", db_path=db_path)
            self.assertTrue(t1["is_bookmarked"])

            alice_bm = filter_programmes(
                student_id="alice",
                bookmarked_only=True,
                reference_date=ref_day,
                db_path=db_path,
            )
            self.assertEqual([p["id"] for p in alice_bm["programmes"]], ["prog-01"])

            bob_bm = filter_programmes(
                student_id="bob",
                bookmarked_only=True,
                reference_date=ref_day,
                db_path=db_path,
            )
            self.assertEqual(bob_bm["visible_count"], 0)

            t2 = toggle_programme_bookmark("alice", "prog-01", db_path=db_path)
            self.assertFalse(t2["is_bookmarked"])

            # 2. Adding deadline writes into placement_applications tracker without duplicates
            added = add_programme_deadline_to_tracker("alice", "prog-03", db_path=db_path)
            self.assertFalse(added["already_tracked"])
            apps = list_applications("alice", reference_date=ref_day, db_path=db_path)
            self.assertEqual(len(apps), 1)
            self.assertEqual(apps[0]["deadline"], added["deadline"])
            self.assertIn("MLH Fellowship", apps[0]["role"])

            duplicate = add_programme_deadline_to_tracker("alice", "prog-03", db_path=db_path)
            self.assertTrue(duplicate["already_tracked"])
            self.assertEqual(len(list_applications("alice", reference_date=ref_day, db_path=db_path)), 1)


class TestFundingMentorshipIntegrationAndTemplates(unittest.TestCase):
    def test_blueprint_template_and_navigation_wiring(self):
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("from blueprints.funding_mentorship import funding_mentorship_bp", routes_init)
        self.assertIn("app.register_blueprint(funding_mentorship_bp)", routes_init)

        tpl = (REPO_ROOT / "templates" / "funding_mentorship.html").read_text(encoding="utf-8")
        self.assertIn("dirFilterYear", tpl)
        self.assertIn("dirFilterGender", tpl)
        self.assertIn("dirFilterBranch", tpl)
        self.assertIn("dirFilterDeadline", tpl)
        self.assertIn("dirBookmarkedOnly", tpl)
        self.assertIn("dirIncludeExpired", tpl)
        self.assertIn("funding_mentorship.js", tpl)

        idx = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/funding-programmes"', idx)

    @unittest.skipUnless(_HAS_JINJA2, "jinja2 not installed")
    def test_template_parses_cleanly_in_jinja2(self):
        env = Environment()
        env.parse((REPO_ROOT / "templates" / "funding_mentorship.html").read_text(encoding="utf-8"))

    @unittest.skipUnless(
        _HAS_FLASK_APP,
        f"Flask runtime unavailable locally: {_FLASK_ERR if not _HAS_FLASK_APP else ''}",
    )
    def test_funding_directory_routes(self):
        app.config["TESTING"] = True
        with app.test_client() as client:
            page = client.get("/funding-programmes")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"Funding &amp; Mentorship Programmes Directory", page.data)

            api_res = client.get("/api/funding-programmes?gender_focus=women_non_binary")
            self.assertEqual(api_res.status_code, 200)
            data = api_res.get_json()
            self.assertTrue(data["success"])
            self.assertGreater(data["visible_count"], 0)


if __name__ == "__main__":
    unittest.main()
