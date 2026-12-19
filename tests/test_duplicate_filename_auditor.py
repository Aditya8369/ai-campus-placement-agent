"""Tests for utils.duplicate_filename_auditor."""

import unittest

from utils.duplicate_filename_auditor import find_near_duplicate_filenames


class TestDuplicateFilenameAuditor(unittest.TestCase):
    """Unit tests for detecting misspelled duplicate filenames."""

    def test_flags_misspelled_duplicate_pairs_and_ignores_distinct_names(self):
        files = ["eligibility_checker.py", "eligibilty_checker.py", "dashboard.py"]
        pairs = find_near_duplicate_filenames(files)
        self.assertEqual(pairs, [("eligibility_checker.py", "eligibilty_checker.py")])


if __name__ == "__main__":
    unittest.main()
