"""Tests for Issue #2226: Accessible Python & Java Code Review Diff Practice."""

import importlib.util
import json
import unittest
from pathlib import Path

from utils.code_review_service import (
    VALID_CATEGORIES,
    VALID_LANGUAGES,
    CodeReviewPracticeError,
    list_diffs_for_student,
    load_code_review_dataset,
    score_code_review_submission,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None


class TestCodeReviewPractice2226(unittest.TestCase):
    def test_dataset_has_at_least_15_python_and_java_diffs_covering_all_categories(self):
        diffs = load_code_review_dataset()
        self.assertGreaterEqual(len(diffs), 15)

        langs = {d["language"] for d in diffs}
        self.assertEqual(langs, set(VALID_LANGUAGES))

        seen_categories = set()
        for d in diffs:
            for iss in d["planted_issues"]:
                seen_categories.add(iss["category"])
        self.assertEqual(seen_categories, set(VALID_CATEGORIES))

    def test_pre_submission_list_strips_explanations_and_planted_issues(self):
        all_diffs = list_diffs_for_student()
        self.assertGreaterEqual(len(all_diffs), 15)
        for item in all_diffs:
            self.assertNotIn("planted_issues", item)
            self.assertNotIn("explanation", json.dumps(item))
            self.assertGreaterEqual(item["expected_issue_count"], 1)

        py_only = list_diffs_for_student(language="python")
        java_only = list_diffs_for_student(language="java")
        self.assertGreaterEqual(len(py_only), 6)
        self.assertGreaterEqual(len(java_only), 6)
        self.assertTrue(all(d["language"] == "python" for d in py_only))
        self.assertTrue(all(d["language"] == "java" for d in java_only))

        sec_diffs = list_diffs_for_student(category="security")
        self.assertGreaterEqual(len(sec_diffs), 4)

    def test_scoring_awards_full_partial_credit_and_reveals_explanations_after_submit(self):
        # 1. Full match on both planted issues
        res_full = score_code_review_submission(
            "cr_py_01",
            "SQL injection via f-string query interpolation on line 2\nSELECT * fetches all columns including sensitive fields",
        )
        self.assertEqual(res_full["matched_count"], 2)
        self.assertEqual(res_full["earned_points"], 2.0)
        self.assertEqual(res_full["score_pct"], 100.0)
        self.assertTrue(all(r.get("explanation") for r in res_full["issue_results"]))

        # 2. Partial credit when student identifies broad category + line without root-cause term
        res_partial = score_code_review_submission(
            "cr_py_03",
            [{"text": "Performance issue in line 4 list scan", "category": "performance"}],
        )
        statuses = {r["id"]: r["status"] for r in res_partial["issue_results"]}
        self.assertIn(statuses["cr_py_03_quadratic"], ("partial", "matched"))
        self.assertGreater(res_partial["earned_points"], 0.0)
        self.assertLessEqual(res_partial["score_pct"], 100.0)

        # 3. Single vague comment on unrelated topic -> partial or missed with explanations revealed
        res_miss = score_code_review_submission("cr_java_02", ["Looks suspicious"])
        self.assertEqual(res_miss["missed_count"], 2)
        self.assertEqual(res_miss["score_pct"], 0.0)
        self.assertTrue(all(r.get("explanation") for r in res_miss["issue_results"]))

        # 4. Rejects empty submission & unknown diff id
        with self.assertRaises(CodeReviewPracticeError):
            score_code_review_submission("cr_py_01", "   ")
        with self.assertRaises(CodeReviewPracticeError):
            score_code_review_submission("unknown_diff", "SQL injection")

    def test_template_uses_accessible_diff_table_without_code_editor_dependency(self):
        html = (REPO_ROOT / "templates" / "code_review_practice.html").read_text(encoding="utf-8")
        self.assertIn("Code Review Practice – AI Campus Placement Agent", html)
        self.assertIn('<table class="table table-sm font-monospace small mb-0" id="crDiffTable">', html)
        self.assertIn('<caption class="visually-hidden">', html)
        self.assertIn('<th scope="col"', html)
        self.assertIn("aria-label=", html)
        self.assertIn('id="crResultsPanel" class="mt-4 d-none"', html)
        # Ensure no external heavy editor dependency is loaded
        for editor_lib in ("codemirror", "monaco-editor", "ace.js"):
            self.assertNotIn(editor_lib, html.lower())

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("code_review_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_code_review_flask_endpoints(self):
        from app import create_app

        app = create_app()
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        client = app.test_client()

        page = client.get("/coding-practice/code-review")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(b"Arbitrary Python object instantiation", page.data)

        list_res = client.get("/api/coding-practice/code-review/diffs?language=java")
        self.assertEqual(list_res.status_code, 200)
        self.assertGreaterEqual(list_res.get_json()["count"], 6)

        sub_res = client.post(
            "/api/coding-practice/code-review/submit",
            json={
                "diff_id": "cr_java_06",
                "issues_text": "Use SecureRandom instead of java.util.Random\nZero-pad with %06d",
            },
        )
        self.assertEqual(sub_res.status_code, 200)
        self.assertGreater(sub_res.get_json()["result"]["score_pct"], 50.0)


if __name__ == "__main__":
    unittest.main()
