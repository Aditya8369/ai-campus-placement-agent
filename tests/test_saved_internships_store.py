"""Tests for utils.saved_internships_store."""

import unittest
from datetime import date

from utils.saved_internships_store import SavedInternshipsStore


class TestSavedInternshipsStore(unittest.TestCase):
    """Unit tests for user-scoped saved internships."""

    def test_save_list_expire_and_remove_are_private_to_user(self):
        store = SavedInternshipsStore()
        store.save_internship("u1", {"id": "int-1", "title": "Backend Intern", "deadline": "2026-12-10"})
        store.save_internship("u1", {"id": "int-2", "title": "ML Intern", "deadline": "2026-12-25"})
        store.save_internship("u2", {"id": "int-3", "title": "Other User", "deadline": "2026-12-25"})

        u1_list = store.list_saved("u1", today=date(2026, 12, 19))
        self.assertEqual(len(u1_list), 2)
        by_id = {item["id"]: item for item in u1_list}
        self.assertTrue(by_id["int-1"]["is_expired"])
        self.assertFalse(by_id["int-2"]["is_expired"])

        self.assertTrue(store.remove_internship("u1", "int-1"))
        self.assertEqual(len(store.list_saved("u1")), 1)
        self.assertEqual(len(store.list_saved("u2")), 1)


if __name__ == "__main__":
    unittest.main()
