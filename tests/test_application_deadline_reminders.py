"""Tests for utils.application_deadline_reminders."""

import unittest
from datetime import date

from utils.application_deadline_reminders import get_upcoming_deadline_reminders


class TestApplicationDeadlineReminders(unittest.TestCase):
    """Unit tests for application deadline reminders."""

    def test_returns_only_deadlines_within_window_sorted_by_urgency(self):
        apps = [
            {"company": "Later", "deadline": "2026-12-30"},
            {"company": "Soon", "deadline": "2026-12-20"},
            {"company": "Past", "deadline": "2026-12-10"},
        ]
        res = get_upcoming_deadline_reminders(apps, within_days=7, today=date(2026, 12, 18))
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["company"], "Soon")
        self.assertEqual(res[0]["days_left"], 2)


if __name__ == "__main__":
    unittest.main()
