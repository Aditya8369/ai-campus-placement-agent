"""Tests for utils.role_mock_interviews."""

import unittest

from utils.role_mock_interviews import get_role_interview_questions


class TestRoleMockInterviews(unittest.TestCase):
    """Unit tests for role-specific mock interviews."""

    def test_returns_role_tailored_questions_and_falls_back_to_sde(self):
        be = get_role_interview_questions("Backend Engineer")
        self.assertTrue(any("REST API" in q for q in be))
        fe = get_role_interview_questions("Frontend Engineer")
        self.assertTrue(any("Accessibility" in q for q in fe))
        generic = get_role_interview_questions("Embedded")
        self.assertEqual(len(generic), 3)


if __name__ == "__main__":
    unittest.main()
