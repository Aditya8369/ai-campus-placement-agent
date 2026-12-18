"""Tests for utils.personalized_prep_dashboard."""

import unittest

from utils.personalized_prep_dashboard import build_personalized_prep_dashboard


class TestPersonalizedPrepDashboard(unittest.TestCase):
    """Unit tests for personalized preparation dashboard."""

    def test_dashboard_aggregates_role_score_and_top_tasks(self):
        dash = build_personalized_prep_dashboard(
            target_role="Backend Engineer",
            ats_score=81,
            pending_tasks=["Solve 2 DP problems", "Update resume", "Mock interview", "Review SQL"],
            upcoming_deadlines=2,
        )
        self.assertEqual(dash["target_role"], "Backend Engineer")
        self.assertEqual(dash["pending_tasks_count"], 4)
        self.assertEqual(len(dash["top_tasks"]), 3)
        self.assertEqual(dash["upcoming_deadlines"], 2)


if __name__ == "__main__":
    unittest.main()
