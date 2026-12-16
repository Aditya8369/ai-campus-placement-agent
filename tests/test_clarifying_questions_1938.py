"""Tests for Issue #1938: requirements & clarifying questions coding drill."""

import json
import unittest
from pathlib import Path

from utils.clarifying_questions_service import (
    CLARIFYING_PROBLEMS_PATH,
    evaluate_clarifying_questions,
    get_public_problems_list,
    load_clarifying_problems,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestClarifyingQuestionsDrill(unittest.TestCase):
    def test_catalog_contains_at_least_10_ambiguous_problems(self):
        problems = load_clarifying_problems(CLARIFYING_PROBLEMS_PATH)
        self.assertGreaterEqual(len(problems), 10)
        for p in problems:
            self.assertTrue(p["ambiguous_prompt"])
            dims = {a["dimension"] for a in p["ambiguities"]}
            self.assertEqual(dims, {"inputs", "constraints", "edge_cases", "expected_output"})

    def test_public_problems_list_withholds_model_questions_before_submit(self):
        public_list = get_public_problems_list()
        self.assertGreaterEqual(len(public_list), 10)
        for item in public_list:
            self.assertNotIn("model_question", json.dumps(item))
            self.assertNotIn("why_it_matters", json.dumps(item))
            self.assertNotIn("keywords", json.dumps(item))
            self.assertEqual(item["ambiguity_count"], 4)

    def test_empty_submission_raises_and_does_not_reveal_model_list(self):
        with self.assertRaises(ValueError):
            evaluate_clarifying_questions("dup_transactions", "   \n  - ")
        with self.assertRaises(KeyError):
            evaluate_clarifying_questions("nonexistent_id", "Is input sorted?")

    def test_evaluates_partial_and_full_clarifying_questions(self):
        # Partial submission covers input fields & empty edge cases, misses constraints & output format
        partial = (
            "1. What fields define a duplicate transaction (ID vs timestamp + amount)?\n"
            "2. How should empty lists or missing fields be handled?"
        )
        res_partial = evaluate_clarifying_questions("dup_transactions", partial)
        self.assertEqual(res_partial["covered_count"], 2)
        self.assertEqual(res_partial["missed_count"], 2)
        self.assertEqual(res_partial["score_pct"], 50.0)
        self.assertEqual(len(res_partial["model_questions"]), 4)
        covered_dims = {c["dimension"] for c in res_partial["covered"]}
        missed_dims = {m["dimension"] for m in res_partial["missed"]}
        self.assertEqual(covered_dims, {"inputs", "edge_cases"})
        self.assertEqual(missed_dims, {"constraints", "expected_output"})

        # Verify every sample problem scores cleanly on full clarifying questions
        for p in load_clarifying_problems():
            sample_submission = [amb["model_question"] for amb in p["ambiguities"]]
            full_res = evaluate_clarifying_questions(p["id"], sample_submission)
            self.assertEqual(full_res["covered_count"], len(p["ambiguities"]), p["id"])
            self.assertEqual(full_res["missed_count"], 0, p["id"])
            self.assertEqual(len(full_res["model_questions"]), len(p["ambiguities"]))

    def test_routes_template_hidden_model_and_navigation_wiring(self):
        cp_py = (REPO_ROOT / "routes" / "coding_practice.py").read_text(encoding="utf-8")
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        tpl = (REPO_ROOT / "templates" / "clarifying_questions.html").read_text(encoding="utf-8")
        cp_tpl = (REPO_ROOT / "templates" / "coding_practice.html").read_text(encoding="utf-8")

        self.assertIn('"/coding-practice/clarifying-questions"', cp_py)
        self.assertIn('"/api/coding-practice/clarifying-questions/evaluate"', cp_py)
        self.assertIn('"clarifying_questions_view"', routes_init)
        self.assertIn('id="clarificationResultsPanel" class="d-none"', tpl)
        self.assertIn('id="clarifyingPreSubmitPlaceholder"', tpl)
        self.assertIn("/coding-practice/clarifying-questions", cp_tpl)


if __name__ == "__main__":
    unittest.main()
