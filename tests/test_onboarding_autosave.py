"""Tests for utils.onboarding_autosave."""

import unittest

from utils.onboarding_autosave import OnboardingProgressStore


class TestOnboardingAutosave(unittest.TestCase):
    """Unit tests for automatic onboarding progress persistence."""

    def test_saves_and_restores_steps_per_user(self):
        store = OnboardingProgressStore()
        store.save_step("u1", "goal", {"target_role": "Backend"})
        store.save_step("u1", "resume", {"uploaded": True})
        progress = store.get_progress("u1")
        self.assertEqual(progress["completed_steps"], ["goal", "resume"])
        self.assertEqual(progress["step_data"]["goal"]["target_role"], "Backend")
        self.assertEqual(store.get_progress("u2")["completed_steps"], [])


if __name__ == "__main__":
    unittest.main()
