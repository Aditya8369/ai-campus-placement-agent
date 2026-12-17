"""Tests for utils.practice_history_router."""

import unittest

from utils.practice_history_router import (
    PracticeHistoryItem,
    filter_history_by_activity,
    normalize_practice_history_entry,
)


class TestPracticeHistoryRouter(unittest.TestCase):
    """Unit tests for separating GD and interview history entries."""

    def test_gd_and_interview_entries_get_distinct_labels_and_routes(self):
        gd = normalize_practice_history_entry(
            {"session_id": "gd-1", "activity_type": "group_discussion", "title": "Remote Work"}
        )
        iv = normalize_practice_history_entry(
            {"session_id": "iv-2", "activity_type": "interview", "title": "Backend SDE"}
        )
        self.assertIsInstance(gd, PracticeHistoryItem)
        self.assertEqual(gd.activity_label, "Group Discussion")
        self.assertEqual(gd.review_url, "/gd/review/gd-1")
        self.assertEqual(iv.activity_label, "Mock Interview")
        self.assertEqual(iv.review_url, "/interview/review/iv-2")

    def test_filter_history_by_activity_separates_types(self):
        entries = [
            {"session_id": "1", "activity_type": "group_discussion"},
            {"session_id": "2", "activity_type": "interview"},
        ]
        gd_only = filter_history_by_activity(entries, activity_type="group_discussion")
        self.assertEqual(len(gd_only), 1)
        self.assertEqual(gd_only[0].session_id, "1")


if __name__ == "__main__":
    unittest.main()
