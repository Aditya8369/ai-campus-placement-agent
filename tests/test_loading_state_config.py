"""Tests for utils.loading_state_config."""

import unittest

from utils.loading_state_config import get_loading_state_config


class TestLoadingStateConfig(unittest.TestCase):
    """Unit tests for slow-action loading states."""

    def test_loading_state_disables_button_and_sets_aria_busy(self):
        active = get_loading_state_config("analyze_resume", is_loading=True)
        self.assertTrue(active["button_disabled"])
        self.assertEqual(active["aria_busy"], "true")
        self.assertIn("Analyzing", active["status_message"])

        idle = get_loading_state_config("analyze_resume", is_loading=False)
        self.assertFalse(idle["button_disabled"])
        self.assertEqual(idle["aria_busy"], "false")
        self.assertEqual(idle["status_message"], "")


if __name__ == "__main__":
    unittest.main()
