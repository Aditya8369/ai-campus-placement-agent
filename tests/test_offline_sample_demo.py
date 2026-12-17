"""Tests for utils.offline_sample_demo."""

import unittest

from utils.offline_sample_demo import get_precomputed_sample_demo


class TestOfflineSampleDemo(unittest.TestCase):
    """Unit tests for keeping sample demo usable without live AI credentials."""

    def test_sample_demo_works_without_ai_credentials_and_labels_live_actions_unavailable(self):
        demo = get_precomputed_sample_demo(ai_available=False)
        self.assertTrue(demo["is_sample_demo"])
        self.assertFalse(demo["live_ai_available"])
        self.assertEqual(demo["ats_score"], 84)
        self.assertIn("unavailable", demo["live_actions_notice"].lower())

    def test_sample_demo_clears_unavailable_notice_when_ai_is_available(self):
        demo = get_precomputed_sample_demo(ai_available=True)
        self.assertTrue(demo["live_ai_available"])
        self.assertEqual(demo["live_actions_notice"], "")


if __name__ == "__main__":
    unittest.main()
