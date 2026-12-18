"""Tests for utils.application_progress_summary."""

import unittest

from utils.application_progress_summary import summarize_application_progress


class TestApplicationProgressSummary(unittest.TestCase):
    """Unit tests for application progress summary."""

    def test_summarizes_counts_by_stage(self):
        apps = [
            {"stage": "Applied"},
            {"stage": "Interview"},
            {"stage": "Interview"},
            {"stage": "Offer"},
        ]
        summary = summarize_application_progress(apps)
        self.assertEqual(summary["total"], 4)
        self.assertEqual(summary["interviews"], 2)
        self.assertEqual(summary["offers"], 1)


if __name__ == "__main__":
    unittest.main()
