"""
Tests for Issue #2388: International Resume Format Guide (US, UK, Europass).
"""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from jinja2 import Environment

from utils.international_resume_service import (
    DATA_FILE_PATH,
    SAMPLE_INDIAN_RESUME,
    InternationalResumeDataError,
    generate_conversion_tips,
    get_international_checklist_state,
    load_international_resume_data,
    save_international_checklist_progress,
    scan_resume_for_abroad_warnings,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)

CLEAN_US_RESUME = """Aarav Sharma
San Francisco, CA | aarav@example.edu | github.com/aaravsharma

EDUCATION
University of California — B.S. Computer Science (Expected May 2027) | GPA: 3.9/4.0

SKILLS
Python, FastAPI, PostgreSQL, Docker, React, AWS

EXPERIENCE
Software Engineering Intern | CloudScale (Jun 2026 - Aug 2026)
- Reduced webhook queue p99 latency by 41% across 12,000 events/minute using Redis streams.

PROJECTS
Campus Study Planner | Python, SQLite
- Built offline-ready scheduler used by 350+ students.
"""


class TestInternationalResumeGuide2388(unittest.TestCase):
    def test_data_file_has_at_least_three_regions_and_last_reviewed_date(self):
        self.assertTrue(DATA_FILE_PATH.is_file())
        dataset = load_international_resume_data()

        # Valid ISO last_reviewed date in the data file
        parsed_date = date.fromisoformat(dataset["last_reviewed"])
        self.assertGreaterEqual(parsed_date.year, 2026)

        regions = dataset["regions"]
        self.assertGreaterEqual(len(regions), 3)
        region_ids = {r["id"] for r in regions}
        self.assertTrue({"us", "uk", "europass"}.issubset(region_ids))

        for reg in regions:
            self.assertTrue(reg["page_length"])
            self.assertTrue(reg["photo_policy"])
            self.assertTrue(reg["personal_details_policy"])
            self.assertGreaterEqual(len(reg["section_order"]), 4)
            self.assertGreaterEqual(len(reg["differences_from_india"]), 3)

    def test_invalid_or_missing_last_reviewed_date_raises_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_file = Path(tmp) / "bad_intl.json"
            payload = json.loads(DATA_FILE_PATH.read_text(encoding="utf-8"))
            payload["last_reviewed"] = "not-a-date"
            bad_file.write_text(json.dumps(payload), encoding="utf-8")

            with self.assertRaises(InternationalResumeDataError):
                load_international_resume_data(data_path=bad_file)

    def test_warnings_highlight_indian_resume_mistakes_when_text_available(self):
        # No text -> empty warnings
        self.assertEqual(scan_resume_for_abroad_warnings("", target_region="us"), [])

        # Indian-format resume -> flags photo, DOB, personal biodata, family/IDs, declaration, phrasing
        warnings = scan_resume_for_abroad_warnings(SAMPLE_INDIAN_RESUME, target_region="us")
        warn_ids = {w["id"] for w in warnings}
        self.assertTrue(
            {
                "warn_dob",
                "warn_photo",
                "warn_personal_biodata",
                "warn_family_or_gov_id",
                "warn_declaration",
                "warn_indian_phrasing",
                "warn_objective_paragraph",
            }.issubset(warn_ids)
        )

        # Excessive word count triggers length warning for 1-page US format
        bloated_resume = CLEAN_US_RESUME + "\n" + ("word " * 620)
        bloated_warnings = scan_resume_for_abroad_warnings(bloated_resume, target_region="us")
        self.assertIn("warn_page_length", {w["id"] for w in bloated_warnings})

        # Clean US resume -> zero warnings
        clean_warnings = scan_resume_for_abroad_warnings(CLEAN_US_RESUME, target_region="us")
        self.assertEqual(clean_warnings, [])

        # Conversion tips adapt per region
        us_tips = generate_conversion_tips(resume_text=SAMPLE_INDIAN_RESUME, target_region="us")
        eu_tips = generate_conversion_tips(resume_text=SAMPLE_INDIAN_RESUME, target_region="europass")
        self.assertTrue(us_tips)
        self.assertTrue(any("CEFR" in t["title"] or "CEFR" in t["detail"] for t in eu_tips))

    def test_checklist_can_be_ticked_and_saved_per_student_and_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "intl_checklist.db")

            initial = get_international_checklist_state(
                student_id="student_abroad_1",
                db_path=db_path,
            )
            self.assertEqual(initial["checked_count"], 0)
            self.assertGreaterEqual(initial["total_count"], 6)

            saved = save_international_checklist_progress(
                ["chk_remove_photo", "chk_remove_dob_age", "chk_remove_declaration"],
                student_id="student_abroad_1",
                target_region="uk",
                db_path=db_path,
            )
            self.assertEqual(saved["target_region"], "uk")
            self.assertEqual(saved["checked_count"], 3)

            # Reloading retrieves ticked items
            reloaded = get_international_checklist_state(
                student_id="student_abroad_1",
                db_path=db_path,
            )
            self.assertEqual(reloaded["target_region"], "uk")
            self.assertEqual(
                reloaded["checked_ids"],
                ["chk_remove_declaration", "chk_remove_dob_age", "chk_remove_photo"],
            )

            # Other student remains isolated
            other = get_international_checklist_state(
                student_id="student_abroad_2",
                db_path=db_path,
            )
            self.assertEqual(other["checked_count"], 0)

            # Anonymous session fallback works without DB ID
            sess: dict = {}
            save_international_checklist_progress(
                ["chk_fix_length"],
                session_store=sess,
                target_region="europass",
            )
            sess_state = get_international_checklist_state(session_store=sess)
            self.assertEqual(sess_state["target_region"], "europass")
            self.assertEqual(sess_state["checked_ids"], ["chk_fix_length"])

    def test_template_syntax_and_blueprint_registration(self):
        tpl_path = REPO_ROOT / "templates" / "international_resume.html"
        html = tpl_path.read_text(encoding="utf-8")
        Environment(autoescape=True).parse(html, name="templates/international_resume.html")

        for marker in (
            "International Resume &amp; CV Format Guide",
            "Last reviewed: {{ dataset.last_reviewed }}",
            "intlTargetRegionSelect",
            "intlChecklistItems",
            "btnSaveIntlChecklist",
            "intlWarningsContainer",
        ):
            self.assertIn(marker, html)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("international_resume_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_international_resume_endpoints(self):
        from app import create_app

        app = create_app()
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        client = app.test_client()

        page = client.get("/international-resume?region=europass")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"International Resume &amp; CV Format Guide", page.data)
        self.assertIn(b"Last reviewed:", page.data)

        guide_res = client.get("/api/international-resume/guide")
        self.assertEqual(guide_res.status_code, 200)
        guide_data = guide_res.get_json()
        self.assertEqual(len(guide_data["regions"]), 3)
        self.assertTrue(guide_data["last_reviewed"])

        analyze_res = client.post(
            "/api/international-resume/analyze",
            json={"target_region": "us", "resume_text": SAMPLE_INDIAN_RESUME},
        )
        self.assertEqual(analyze_res.status_code, 200)
        self.assertGreaterEqual(analyze_res.get_json()["warnings_count"], 5)

        chk_res = client.post(
            "/api/international-resume/checklist",
            json={"target_region": "uk", "checked_ids": ["chk_remove_photo", "chk_remove_dob_age"]},
        )
        self.assertEqual(chk_res.status_code, 200)
        self.assertEqual(chk_res.get_json()["checked_count"], 2)


if __name__ == "__main__":
    unittest.main()
