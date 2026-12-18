"""Tests for utils.complete_data_export."""

import unittest

from utils.complete_data_export import build_complete_user_data_export


class TestCompleteDataExport(unittest.TestCase):
    """Unit tests for complete personal data export."""

    def test_export_includes_all_user_sections_and_timestamp(self):
        bundle = build_complete_user_data_export(
            user_id="u-42",
            profile={"name": "Aarav"},
            analyses=[{"id": "an-1"}],
            applications=[{"id": "app-1"}],
            interviews=[{"id": "iv-1"}],
        )
        self.assertEqual(bundle["user_id"], "u-42")
        self.assertEqual(len(bundle["analyses"]), 1)
        self.assertEqual(len(bundle["applications"]), 1)
        self.assertEqual(len(bundle["interviews"]), 1)
        self.assertIn("exported_at", bundle)


if __name__ == "__main__":
    unittest.main()
