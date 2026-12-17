"""Tests for utils.pitch_version_diff."""

import unittest

from utils.pitch_version_diff import PitchComparisonResult, compare_pitch_versions


class TestPitchVersionDiff(unittest.TestCase):
    """Unit tests for comparing two introduction pitch versions."""

    def test_compare_pitch_versions_identifies_added_removed_and_word_delta(self):
        old = "Hi, I am Alex.\nI like coding."
        new = "Hi, I am Alex.\nI build scalable Python backends."
        res = compare_pitch_versions(old, new)
        self.assertIsInstance(res, PitchComparisonResult)
        self.assertTrue(res.has_changes)
        self.assertEqual(res.unchanged_lines, ["Hi, I am Alex."])
        self.assertEqual(res.removed_lines, ["I like coding."])
        self.assertEqual(res.added_lines, ["I build scalable Python backends."])
        self.assertEqual(res.word_delta, 2)

    def test_identical_pitches_report_no_changes(self):
        res = compare_pitch_versions("Same pitch.", "Same pitch.")
        self.assertFalse(res.has_changes)
        self.assertEqual(res.word_delta, 0)


if __name__ == "__main__":
    unittest.main()
