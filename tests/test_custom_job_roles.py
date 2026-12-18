"""Tests for utils.custom_job_roles."""

import unittest

from utils.custom_job_roles import BUILTIN_JOB_ROLES, resolve_target_role


class TestCustomJobRoles(unittest.TestCase):
    """Unit tests for expanded job roles and custom role support."""

    def test_builtin_roles_include_diverse_tracks_and_custom_role_overrides(self):
        self.assertGreaterEqual(len(BUILTIN_JOB_ROLES), 10)
        self.assertEqual(resolve_target_role("Backend Engineer", "Embedded Systems Engineer"), "Embedded Systems Engineer")
        self.assertEqual(resolve_target_role("Data Analyst", ""), "Data Analyst")

    def test_invalid_custom_role_raises_value_error(self):
        with self.assertRaises(ValueError):
            resolve_target_role("", "A")


if __name__ == "__main__":
    unittest.main()
