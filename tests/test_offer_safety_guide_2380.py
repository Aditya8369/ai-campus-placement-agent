"""
Tests for Issue #2380: Post-Offer Safety, Etiquette & BGV Guide.
"""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment

from utils.offer_safety_service import (
    DATA_FILE_PATH,
    OfferSafetyError,
    get_offer_safety_state,
    load_offer_safety_guide,
    save_offer_safety_progress,
)
from utils.post_offer_checklist import REQUIRED_DOCUMENTS, evaluate_document_readiness

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)


class TestOfferSafetyGuide2380(unittest.TestCase):
    def test_guide_covers_five_do_dont_topics_bgv_and_company_variation_notice(self):
        self.assertTrue(DATA_FILE_PATH.is_file())
        guide = load_offer_safety_guide()

        disclaimer = guide["company_variation_disclaimer"].lower()
        self.assertIn("differ by company", disclaimer)

        cat_ids = {c["id"] for c in guide["categories"]}
        self.assertEqual(
            cat_ids,
            {"documents", "communication", "social_media", "other_offers", "notice_periods"},
        )
        for cat in guide["categories"]:
            self.assertGreaterEqual(len(cat["do_list"]), 2)
            self.assertGreaterEqual(len(cat["dont_list"]), 2)

        self.assertGreaterEqual(len(guide["bgv_reminders"]), 3)
        self.assertGreaterEqual(len(guide["checklist"]), 5)

    def test_checklist_items_can_be_ticked_saved_and_adapted_to_joining_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "offer_safety.db")

            initial = get_offer_safety_state(student_id="stu_offer_1", db_path=db_path)
            self.assertEqual(initial["checked_count"], 0)
            self.assertEqual(initial["joining_date"], "")
            self.assertTrue(all(item["due_date"] is None for item in initial["checklist"]))

            # Set joining date 2027-07-01 and tick 2 checklist items
            saved = save_offer_safety_progress(
                student_id="stu_offer_1",
                joining_date="2027-07-01",
                checked_ids=["chk_read_offer_clauses", "chk_gather_transcripts"],
                db_path=db_path,
            )
            self.assertEqual(saved["joining_date"], "2027-07-01")
            self.assertEqual(saved["checked_count"], 2)

            by_id = {item["id"]: item for item in saved["checklist"]}
            # 45 days before 2027-07-01 -> 2027-05-17; 30 days before -> 2027-06-01; 1 day before -> 2027-06-30
            self.assertEqual(by_id["chk_read_offer_clauses"]["due_date"], "2027-05-17")
            self.assertEqual(by_id["chk_gather_transcripts"]["due_date"], "2027-06-01")
            self.assertEqual(by_id["chk_day_one_logistics"]["due_date"], "2027-06-30")
            self.assertTrue(by_id["chk_read_offer_clauses"]["checked"])
            self.assertFalse(by_id["chk_day_one_logistics"]["checked"])

            # Updating joining date adapts all dates while preserving ticked items
            shifted = save_offer_safety_progress(
                student_id="stu_offer_1",
                joining_date="2027-08-01",
                db_path=db_path,
            )
            shifted_by_id = {item["id"]: item for item in shifted["checklist"]}
            self.assertEqual(shifted_by_id["chk_gather_transcripts"]["due_date"], "2027-07-02")
            self.assertEqual(shifted["checked_count"], 2)

            # Invalid date format raises cleanly
            with self.assertRaises(OfferSafetyError):
                save_offer_safety_progress(
                    student_id="stu_offer_1",
                    joining_date="15/06/2027",
                    db_path=db_path,
                )

            # Other student stays isolated
            other = get_offer_safety_state(student_id="stu_offer_2", db_path=db_path)
            self.assertEqual(other["checked_count"], 0)
            self.assertEqual(other["joining_date"], "")

    def test_existing_post_offer_checklist_feature_unchanged(self):
        summary = evaluate_document_readiness(REQUIRED_DOCUMENTS[:2])
        self.assertFalse(summary["ready"])
        self.assertEqual(summary["completed_count"], 2)
        self.assertEqual(len(summary["missing"]), len(REQUIRED_DOCUMENTS) - 2)

    def test_template_syntax_and_blueprint_registration(self):
        env = Environment(autoescape=True)
        for path_str in (
            "templates/offer_safety.html",
            "templates/offer_checklist.html",
            "templates/base.html",
        ):
            src = (REPO_ROOT / path_str).read_text(encoding="utf-8")
            env.parse(src, name=path_str)

        html = (REPO_ROOT / "templates" / "offer_safety.html").read_text(encoding="utf-8")
        for marker in (
            "Post-Offer Safety &amp; Background Verification Guide",
            "joiningDateInput",
            "offerSafetyChecklistItems",
            "Typical BGV Verification Steps",
            "offerSafetyDisclaimer",
        ):
            self.assertIn(marker, html)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("offer_safety_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_offer_safety_endpoints(self):
        import utils.offer_safety_service as os_mod
        from app import create_app

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False
            orig_db = os_mod.Config.DATABASE_PATH
            os_mod.Config.DATABASE_PATH = str(Path(tmp) / "flask_offer_safety.db")
            try:
                client = app.test_client()
                with client.session_transaction() as sess:
                    sess["user_id"] = "offer_http_user"

                page = client.get("/offer-safety")
                self.assertEqual(page.status_code, 200)
                self.assertIn(b"differ by company", page.data)

                save_res = client.post(
                    "/api/offer-safety/progress",
                    json={"joining_date": "2027-07-01", "checked_ids": ["chk_gather_transcripts"]},
                )
                self.assertEqual(save_res.status_code, 200)
                self.assertEqual(save_res.get_json()["checked_count"], 1)

                reload_res = client.get("/api/offer-safety/state")
                self.assertEqual(reload_res.status_code, 200)
                self.assertEqual(reload_res.get_json()["joining_date"], "2027-07-01")
                self.assertEqual(reload_res.get_json()["checked_count"], 1)
            finally:
                os_mod.Config.DATABASE_PATH = orig_db


if __name__ == "__main__":
    unittest.main()
