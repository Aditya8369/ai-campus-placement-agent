"""Tests for utils.demo_sample_marker."""

import unittest

from utils.demo_sample_marker import (
    SAMPLE_BADGE_TEXT,
    is_sample_payload,
    mark_payload_as_sample,
    should_save_to_user_history,
)


class TestDemoSampleMarker(unittest.TestCase):
    """Unit tests for marking sample-derived content across the demo flow."""

    def test_mark_payload_as_sample_sets_badge_and_blocks_history_save(self):
        result = mark_payload_as_sample({"ats_score": 82}, demo_scenario="backend_sample")
        self.assertTrue(is_sample_payload(result))
        self.assertFalse(should_save_to_user_history(result))
        self.assertEqual(result["sample_badge"], SAMPLE_BADGE_TEXT)
        self.assertEqual(result["demo_scenario"], "backend_sample")

    def test_real_user_payload_is_allowed_in_history(self):
        real = {"ats_score": 75, "user_id": "u1"}
        self.assertFalse(is_sample_payload(real))
        self.assertTrue(should_save_to_user_history(real))


if __name__ == "__main__":
    unittest.main()
