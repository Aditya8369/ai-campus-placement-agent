import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.weak_phrasing_linter import RULES_CATALOG, lint_resume_phrasing

ROOT_DIR = Path(__file__).resolve().parent.parent
RULES_DOC = ROOT_DIR / "docs" / "WEAK_PHRASING_RULES.md"


class TestWeakPhrasingLinter(unittest.TestCase):
    def test_flags_all_weak_phrasing_rules_with_suggestions(self):
        weak_resume = """
EXPERIENCE
- The payment service was developed by our engineering group.
- Responsible for building REST APIs in order to support mobile clients.
- I created automated tests for my team.
- Built the authentication service using Flask.
- Built the notification worker with Redis.
- Built the analytics exporter in Python.
- Develops deployment scripts for staging servers.
"""
        res = lint_resume_phrasing(weak_resume)
        self.assertTrue(res["success"])
        self.assertFalse(res["is_clean"])

        found_rules = {f["rule_id"] for f in res["findings"]}
        for expected_rule in (
            "passive_voice",
            "filler_phrase",
            "first_person_pronoun",
            "inconsistent_tense",
            "repeated_opening_verb",
        ):
            self.assertIn(expected_rule, found_rules)

        for finding in res["findings"]:
            self.assertTrue(finding["original_sentence"])
            self.assertTrue(finding["suggested_replacement"])
            self.assertNotEqual(
                finding["original_sentence"],
                finding["suggested_replacement"],
            )

    def test_clean_text_produces_no_warnings(self):
        clean_resume = """
EXPERIENCE
- Engineered Flask REST APIs backed by PostgreSQL, reducing p95 latency by 28%.
- Automated Docker image builds and schema migrations across 3 staging environments.
- Designed modular React components for the student placement dashboard.
- Integrated PyTest regression checks into CI pipelines.
"""
        res = lint_resume_phrasing(clean_resume)
        self.assertTrue(res["success"])
        self.assertTrue(res["is_clean"])
        self.assertEqual(res["total_findings"], 0)
        self.assertEqual(res["findings"], [])

    def test_deterministic_and_every_rule_is_documented(self):
        sample = "- Responsible for maintaining legacy scripts."
        r1 = lint_resume_phrasing(sample)
        r2 = lint_resume_phrasing(sample)
        self.assertEqual(r1["findings"], r2["findings"])

        doc = RULES_DOC.read_text(encoding="utf-8")
        for rule in RULES_CATALOG:
            self.assertIn(rule["rule_id"], doc, f"Rule '{rule['rule_id']}' missing from WEAK_PHRASING_RULES.md")


if __name__ == "__main__":
    unittest.main()
