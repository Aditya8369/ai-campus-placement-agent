"""Tests for utils.dashboard_next_step."""

import unittest

from utils.dashboard_next_step import recommend_dashboard_next_step


class TestDashboardNextStep(unittest.TestCase):
    """Unit tests for recommending one clear next step on the dashboard."""

    def test_recommends_resume_first_then_goal_then_interview_then_tracker(self):
        self.assertEqual(recommend_dashboard_next_step({})["cta_url"], "/")
        self.assertEqual(recommend_dashboard_next_step({"has_resume": True})["cta_url"], "/goals")
        self.assertEqual(
            recommend_dashboard_next_step({"has_resume": True, "has_goal": True})["cta_url"],
            "/interview",
        )
        self.assertEqual(
            recommend_dashboard_next_step(
                {"has_resume": True, "has_goal": True, "has_interview_practice": True}
            )["cta_url"],
            "/applications",
        )


if __name__ == "__main__":
    unittest.main()
