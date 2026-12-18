"""Tests for utils.resume_version_naming."""

import unittest

from utils.resume_version_naming import normalize_resume_version_name


class TestResumeVersionNaming(unittest.TestCase):
    """Unit tests for resume version naming."""

    def test_custom_name_preserved_and_empty_uses_role_default(self):
        self.assertEqual(normalize_resume_version_name("  Backend_v2  ", "SDE", 2), "Backend_v2")
        self.assertEqual(normalize_resume_version_name("", "Backend Engineer", 3), "Backend Engineer Resume v3")
        self.assertEqual(normalize_resume_version_name(None), "Resume v1")


if __name__ == "__main__":
    unittest.main()
