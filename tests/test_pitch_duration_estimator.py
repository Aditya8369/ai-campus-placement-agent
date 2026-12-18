"""Tests for utils.pitch_duration_estimator."""

import unittest

from utils.pitch_duration_estimator import PitchDurationCheck, estimate_pitch_duration


class TestPitchDurationEstimator(unittest.TestCase):
    """Unit tests for introduction pitch speaking-time estimation."""

    def test_long_pitch_warns_without_blocking_save(self):
        long_pitch = "word " * 140
        check = estimate_pitch_duration(long_pitch, target_seconds=30, wpm=135)
        self.assertIsInstance(check, PitchDurationCheck)
        self.assertTrue(check.is_too_long)
        self.assertTrue(check.can_save)
        self.assertIn("longer than your 30s target", check.warning_message)

    def test_on_target_pitch_has_no_warning(self):
        good_pitch = "word " * 65
        check = estimate_pitch_duration(good_pitch, target_seconds=30, wpm=135)
        self.assertFalse(check.is_too_long)
        self.assertFalse(check.is_too_short)
        self.assertEqual(check.warning_message, "")


if __name__ == "__main__":
    unittest.main()
