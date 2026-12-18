"""Tests for utils.page_feedback_helper."""

import unittest

from utils.page_feedback_helper import build_page_feedback_payload


class TestPageFeedbackHelper(unittest.TestCase):
    """Unit tests for page-level feedback button payloads."""

    def test_build_page_feedback_payload_clamps_rating_and_trims_comment(self):
        payload = build_page_feedback_payload("/dashboard", rating=9, comment="  Very helpful!  ")
        self.assertEqual(payload["page_path"], "/dashboard")
        self.assertEqual(payload["rating"], 5)
        self.assertEqual(payload["comment"], "Very helpful!")


if __name__ == "__main__":
    unittest.main()
