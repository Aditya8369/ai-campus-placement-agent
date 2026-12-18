"""Tests for utils.scoring_version_comparator."""

import unittest

from utils.scoring_version_comparator import (
    attach_scoring_version,
    compare_analysis_scoring_versions,
)


class TestScoringVersionComparator(unittest.TestCase):
    """Unit tests for identifying different scoring versions in comparisons."""

    def test_different_versions_produce_clear_comparison_notice(self):
        old_res = attach_scoring_version({"ats_score": 72}, scoring_version="v1.0")
        new_res = attach_scoring_version({"ats_score": 81}, scoring_version="v2.0")
        cmp_res = compare_analysis_scoring_versions(old_res, new_res)
        self.assertTrue(cmp_res["versions_differ"])
        self.assertIn("v1.0 vs v2.0", cmp_res["comparison_notice"])

    def test_same_versions_produce_no_warning(self):
        a = attach_scoring_version({"ats_score": 70}, scoring_version="v2.0")
        b = attach_scoring_version({"ats_score": 75}, scoring_version="v2.0")
        cmp_res = compare_analysis_scoring_versions(a, b)
        self.assertFalse(cmp_res["versions_differ"])
        self.assertEqual(cmp_res["comparison_notice"], "")


if __name__ == "__main__":
    unittest.main()
