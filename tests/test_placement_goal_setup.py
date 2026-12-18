"""Tests for utils.placement_goal_setup."""

import unittest

from utils.placement_goal_setup import PlacementGoalConfig, build_placement_goal


class TestPlacementGoalSetup(unittest.TestCase):
    """Unit tests for placement goal setup."""

    def test_build_placement_goal_normalizes_and_bounds_hours(self):
        goal = build_placement_goal("Backend Engineer", ["Acme", "  ", "Globex"], 2026, 80)
        self.assertIsInstance(goal, PlacementGoalConfig)
        self.assertEqual(goal.target_companies, ["Acme", "Globex"])
        self.assertEqual(goal.weekly_hours, 60)

    def test_empty_role_raises_value_error(self):
        with self.assertRaises(ValueError):
            build_placement_goal("  ", [], 2026, 10)


if __name__ == "__main__":
    unittest.main()
