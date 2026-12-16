"""Tests for utils.application_stage_updater."""

import unittest

from utils.application_stage_updater import update_application_stage_preserving_fields


class TestApplicationStageUpdater(unittest.TestCase):
    """Unit tests for preserving application notes and fields on stage change."""

    def test_stage_change_preserves_notes_links_and_dates(self):
        original = {
            "id": "app-1",
            "company": "Acme Corp",
            "role": "Backend Engineer",
            "stage": "Applied",
            "notes": "Referred by alumni; focus on system design.",
            "applied_date": "2026-12-01",
            "job_link": "https://example.com/jobs/1",
        }
        updated = update_application_stage_preserving_fields(
            original,
            new_stage="Interview",
            updated_at="2026-12-10T10:00:00Z",
        )
        self.assertEqual(updated["stage"], "Interview")
        self.assertEqual(updated["notes"], original["notes"])
        self.assertEqual(updated["applied_date"], original["applied_date"])
        self.assertEqual(updated["job_link"], original["job_link"])
        self.assertEqual(original["stage"], "Applied")

    def test_explicit_clear_fields_only_clears_requested_fields(self):
        original = {"id": "app-2", "stage": "Applied", "notes": "Old note", "job_link": "https://a.com"}
        updated = update_application_stage_preserving_fields(
            original,
            new_stage="Offer",
            explicit_clear_fields=["notes"],
        )
        self.assertEqual(updated["notes"], "")
        self.assertEqual(updated["job_link"], "https://a.com")

    def test_empty_stage_raises_value_error(self):
        with self.assertRaises(ValueError):
            update_application_stage_preserving_fields({"id": "1", "stage": "Applied"}, "   ")


if __name__ == "__main__":
    unittest.main()
