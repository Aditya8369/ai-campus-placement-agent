"""Tests for utils.private_analysis_notes."""

import unittest

from utils.private_analysis_notes import PrivateAnalysisNoteStore


class TestPrivateAnalysisNotes(unittest.TestCase):
    """Unit tests for private per-analysis notes."""

    def test_notes_are_scoped_to_user_and_included_in_export_and_delete(self):
        store = PrivateAnalysisNoteStore()
        store.set_note("u1", "an-1", "Updated project bullets after review.")
        store.set_note("u2", "an-1", "Other user note.")

        self.assertEqual(store.get_note("u1", "an-1"), "Updated project bullets after review.")
        self.assertEqual(store.export_user_notes("u1"), {"an-1": "Updated project bullets after review."})
        self.assertTrue(store.delete_note("u1", "an-1"))
        self.assertIsNone(store.get_note("u1", "an-1"))
        self.assertEqual(store.get_note("u2", "an-1"), "Other user note.")


if __name__ == "__main__":
    unittest.main()
