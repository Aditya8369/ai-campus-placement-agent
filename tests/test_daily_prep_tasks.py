"""Tests for utils.daily_prep_tasks."""

import unittest

from utils.daily_prep_tasks import generate_daily_prep_tasks, toggle_daily_task


class TestDailyPrepTasks(unittest.TestCase):
    """Unit tests for daily preparation tasks."""

    def test_generate_and_toggle_daily_tasks(self):
        tasks = generate_daily_prep_tasks("System Design")
        self.assertEqual(len(tasks), 3)
        self.assertFalse(tasks[0]["completed"])
        toggled = toggle_daily_task(tasks, "task-1")
        self.assertTrue(toggled[0]["completed"])
        self.assertFalse(toggled[1]["completed"])


if __name__ == "__main__":
    unittest.main()
