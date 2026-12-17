"""Tests for utils.keyword_evidence_checker."""

import unittest

from utils.keyword_evidence_checker import classify_skill_evidence


class TestKeywordEvidenceChecker(unittest.TestCase):
    """Unit tests for distinguishing skill mentions from demonstrated evidence."""

    def test_distinguishes_demonstrated_vs_mentioned_only_vs_missing(self):
        skills_sec = "Skills: Python, Docker, Kubernetes"
        exp_sec = "Built a Flask REST API in Python with automated tests."

        py = classify_skill_evidence("Python", skills_sec, exp_sec)
        dk = classify_skill_evidence("Docker", skills_sec, exp_sec)
        go = classify_skill_evidence("Go", skills_sec, exp_sec)

        self.assertEqual(py["status"], "demonstrated")
        self.assertEqual(dk["status"], "mentioned_only")
        self.assertIn("no project or experience", dk["explanation"].lower())
        self.assertEqual(go["status"], "missing")


if __name__ == "__main__":
    unittest.main()
