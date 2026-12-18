"""Tests for utils.history_deletion_guard."""

import unittest

from utils.history_deletion_guard import (
    build_delete_confirmation,
    clear_all_history_items,
    delete_single_history_item,
)


class TestHistoryDeletionGuard(unittest.TestCase):
    """Unit tests for distinct single-item deletion vs. bulk clear."""

    def test_delete_single_item_preserves_other_records(self):
        items = [{"id": "1", "title": "A"}, {"id": "2", "title": "B"}]
        remaining = delete_single_history_item(items, "1")
        self.assertEqual(remaining, [{"id": "2", "title": "B"}])

    def test_clear_all_requires_explicit_confirmation_and_has_distinct_copy(self):
        single_copy = build_delete_confirmation("single", item_label="Resume #1")
        bulk_copy = build_delete_confirmation("clear_all", total_count=5)
        self.assertNotEqual(single_copy["action_label"], bulk_copy["action_label"])
        self.assertIn("Only", single_copy["confirm_message"])
        self.assertIn("all 5", bulk_copy["confirm_message"])

        with self.assertRaises(ValueError):
            clear_all_history_items(confirmed=False)
        self.assertEqual(clear_all_history_items(confirmed=True), [])


if __name__ == "__main__":
    unittest.main()
