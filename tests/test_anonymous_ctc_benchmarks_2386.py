"""
Tests for Issue #2386: Anonymous Campus CTC Benchmarks, Outliers & Admin Moderation.
"""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment

from utils.ctc_benchmarks_service import (
    DEFAULT_MIN_REPORTS,
    CtcBenchmarkError,
    list_aggregated_ctc_benchmarks,
    list_ctc_moderation_queue,
    moderate_ctc_report,
    submit_anonymous_ctc_report,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)


class TestAnonymousCtcBenchmarks2386(unittest.TestCase):
    def test_ranges_shown_only_after_minimum_report_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "ctc_threshold.db")

            # 1st report -> hidden behind threshold
            submit_anonymous_ctc_report(
                {"company": "Adobe", "role": "MTS-1", "year": 2026, "fixed_lpa": 18.0, "variable_lpa": 2.0},
                db_path=db_path,
            )
            agg1 = list_aggregated_ctc_benchmarks(db_path=db_path)
            self.assertEqual(agg1["published_count"], 0)
            self.assertEqual(agg1["pending_count"], 1)
            self.assertEqual(agg1["pending_buckets"][0]["reports_needed"], DEFAULT_MIN_REPORTS - 1)
            # Ensure individual numbers are not leaked before threshold
            self.assertNotIn("18.0", json.dumps(agg1))

            # 2nd report -> still hidden
            submit_anonymous_ctc_report(
                {"company": "Adobe", "role": "MTS-1", "year": 2026, "fixed_lpa": 19.0, "variable_lpa": 2.5},
                db_path=db_path,
            )
            agg2 = list_aggregated_ctc_benchmarks(db_path=db_path)
            self.assertEqual(agg2["published_count"], 0)
            self.assertEqual(agg2["pending_buckets"][0]["reports_needed"], 1)

            # 3rd report -> unlocks aggregated ranges
            submit_anonymous_ctc_report(
                {"company": "adobe", "role": "mts-1", "year": 2026, "fixed_lpa": 20.0, "variable_lpa": 3.0},
                db_path=db_path,
            )
            agg3 = list_aggregated_ctc_benchmarks(db_path=db_path)
            self.assertEqual(agg3["published_count"], 1)
            self.assertEqual(agg3["pending_count"], 0)

            bench = agg3["benchmarks"][0]
            self.assertEqual(bench["report_count"], 3)
            self.assertEqual(bench["fixed_lpa"], {"min": 18.0, "median": 19.0, "max": 20.0})
            self.assertEqual(bench["variable_lpa"], {"min": 2.0, "median": 2.5, "max": 3.0})
            self.assertEqual(bench["total_ctc_lpa"], {"min": 20.0, "median": 21.5, "max": 23.0})

    def test_submissions_are_anonymous_and_untraceable_from_schema_and_display(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "ctc_anon.db")

            for fixed in (12.0, 13.0, 14.0):
                submit_anonymous_ctc_report(
                    {"company": "Flipkart", "role": "SDE-1", "year": 2026, "fixed_lpa": fixed, "variable_lpa": 1.5},
                    db_path=db_path,
                )

            conn = sqlite3.connect(db_path)
            cols = {row[1] for row in conn.execute("PRAGMA table_info(anonymous_ctc_reports)").fetchall()}
            conn.close()

            for forbidden_col in ("user_id", "student_id", "email", "ip_address", "session_id", "submitter"):
                self.assertNotIn(forbidden_col, cols)

            agg = list_aggregated_ctc_benchmarks(db_path=db_path)
            serialized = json.dumps(agg)
            for trace_key in ("created_at", "id", "user_id", "student_id", "email"):
                self.assertNotIn(f'"{trace_key}"', serialized)

            with self.assertRaises(CtcBenchmarkError):
                submit_anonymous_ctc_report(
                    {"company": "me@example.com", "role": "SDE-1", "year": 2026, "fixed_lpa": 12.0},
                    db_path=db_path,
                )

    def test_outliers_are_flagged_excluded_and_removable_by_admin(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "ctc_outliers.db")

            # Seed 3 baseline reports
            for fixed in (10.0, 11.0, 12.0):
                r = submit_anonymous_ctc_report(
                    {"company": "Infosys", "role": "SP", "year": 2026, "fixed_lpa": fixed, "variable_lpa": 1.0},
                    db_path=db_path,
                )
                self.assertFalse(r["flagged_for_review"])

            # Outlier 1: sharp cohort deviation (85 LPA vs ~12 LPA median)
            outlier_receipt = submit_anonymous_ctc_report(
                {"company": "Infosys", "role": "SP", "year": 2026, "fixed_lpa": 80.0, "variable_lpa": 5.0},
                db_path=db_path,
            )
            self.assertTrue(outlier_receipt["flagged_for_review"])
            self.assertEqual(outlier_receipt["moderation_status"], "flagged")

            # Outlier 2: variable exceeds 150% of fixed pay
            skewed_receipt = submit_anonymous_ctc_report(
                {"company": "Infosys", "role": "SP", "year": 2026, "fixed_lpa": 6.0, "variable_lpa": 12.0},
                db_path=db_path,
            )
            self.assertTrue(skewed_receipt["flagged_for_review"])

            # Flagged outliers must NOT skew published benchmarks
            agg = list_aggregated_ctc_benchmarks(db_path=db_path)
            self.assertEqual(agg["benchmarks"][0]["report_count"], 3)
            self.assertEqual(agg["benchmarks"][0]["total_ctc_lpa"]["max"], 13.0)

            # Admin moderation queue lists both flagged items
            queue = list_ctc_moderation_queue(status_filter="flagged", db_path=db_path)
            self.assertEqual(queue["summary"]["flagged"], 2)
            self.assertEqual(len(queue["items"]), 2)

            # Admin removes both outliers
            first_id = queue["items"][0]["id"]
            second_id = queue["items"][1]["id"]
            res_del_1 = moderate_ctc_report(report_id=first_id, action="remove", db_path=db_path)
            self.assertTrue(res_del_1["deleted"])
            res_del_2 = moderate_ctc_report(report_id=second_id, action="remove", db_path=db_path)
            self.assertTrue(res_del_2["deleted"])

            self.assertEqual(list_ctc_moderation_queue(status_filter="flagged", db_path=db_path)["items"], [])

            # Admin removing a baseline report drops bucket back below threshold (2 < 3)
            approved_queue = list_ctc_moderation_queue(status_filter="approved", db_path=db_path)
            moderate_ctc_report(report_id=approved_queue["items"][0]["id"], action="remove", db_path=db_path)
            agg_after = list_aggregated_ctc_benchmarks(db_path=db_path)
            self.assertEqual(agg_after["published_count"], 0)
            self.assertEqual(agg_after["pending_count"], 1)

    def test_template_syntax_and_blueprint_registration(self):
        env = Environment(autoescape=True)
        for path_str in (
            "templates/ctc_benchmarks.html",
            "templates/admin_ctc_moderation.html",
            "templates/ctc_calculator.html",
            "templates/admin_moderation.html",
        ):
            src = (REPO_ROOT / path_str).read_text(encoding="utf-8")
            env.parse(src, name=path_str)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("ctc_benchmarks_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_ctc_benchmark_and_admin_endpoints(self):
        import config
        from app import create_app

        app = create_app()
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        client = app.test_client()

        page = client.get("/ctc-benchmarks")
        self.assertEqual(page.status_code, 200)

        # Admin moderation requires admin credentials
        unauth = client.get("/api/admin/ctc-reports")
        self.assertEqual(unauth.status_code, 403)

        admin_key = getattr(config, "ADMIN_SECRET_KEY", "admin-default-secret-key-2026")
        res = client.post(
            "/api/ctc-benchmarks/submit",
            json={"company": "Microsoft", "role": "SDE-1", "year": 2026, "fixed_lpa": 140.0, "variable_lpa": 5.0},
        )
        self.assertEqual(res.status_code, 201)
        self.assertTrue(res.get_json()["report"]["flagged_for_review"])

        auth_q = client.get("/api/admin/ctc-reports", headers={"X-Admin-Key": admin_key})
        self.assertEqual(auth_q.status_code, 200)
        rid = auth_q.get_json()["queue"]["items"][0]["id"]

        del_res = client.delete(f"/api/admin/ctc-reports/{rid}", headers={"X-Admin-Key": admin_key})
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.get_json()["deleted"])


if __name__ == "__main__":
    unittest.main()
