"""Tests for utils.profile_completion_meter."""

import unittest

from utils.profile_completion_meter import compute_profile_completion


class TestProfileCompletionMeter(unittest.TestCase):
    """Unit tests for profile completion progress bar calculation."""

    def test_partial_and_complete_profile_percentages(self):
        partial = compute_profile_completion({"name": "A", "email": "a@b.com", "target_role": "SDE"})
        self.assertEqual(partial["percentage"], 50)
        self.assertFalse(partial["is_complete"])
        self.assertEqual(len(partial["missing_fields"]), 3)

        full = compute_profile_completion(
            {
                "name": "A",
                "email": "a@b.com",
                "graduation_year": 2026,
                "target_role": "SDE",
                "resume_uploaded": True,
                "skills": ["Python"],
            }
        )
        self.assertEqual(full["percentage"], 100)
        self.assertTrue(full["is_complete"])


if __name__ == "__main__":
    unittest.main()
