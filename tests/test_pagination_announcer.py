"""Tests for utils.pagination_announcer."""

import unittest

from utils.pagination_announcer import (
    PaginationAccessibilityState,
    build_pagination_a11y_state,
)


class TestPaginationAnnouncer(unittest.TestCase):
    """Unit tests for accessible pagination state and announcements."""

    def test_middle_page_computes_range_and_polite_announcement(self):
        state = build_pagination_a11y_state(current_page=2, page_size=10, total_items=25, item_label="analyses")
        self.assertIsInstance(state, PaginationAccessibilityState)
        self.assertEqual(state.start_item, 11)
        self.assertEqual(state.end_item, 20)
        self.assertEqual(state.total_pages, 3)
        self.assertTrue(state.has_previous)
        self.assertTrue(state.has_next)
        self.assertEqual(state.aria_live, "polite")
        self.assertEqual(state.announcement_text, "Page 2 of 3: showing 11 to 20 of 25 analyses.")

    def test_empty_results_announces_zero_items(self):
        state = build_pagination_a11y_state(current_page=1, page_size=10, total_items=0)
        self.assertEqual(state.start_item, 0)
        self.assertEqual(state.end_item, 0)
        self.assertFalse(state.has_previous)
        self.assertFalse(state.has_next)
        self.assertEqual(state.announcement_text, "Showing 0 results.")


if __name__ == "__main__":
    unittest.main()
