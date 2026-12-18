"""Tests for utils.immutable_export_binder."""

import unittest

from utils.immutable_export_binder import bind_export_to_analysis_record


class TestImmutableExportBinder(unittest.TestCase):
    """Unit tests for preventing exports from mixing two analyses."""

    def test_bind_export_creates_isolated_snapshot_immune_to_later_mutations(self):
        live_record = {"analysis_id": "an-1", "ats_score": 88, "skills": ["Python"]}
        bound = bind_export_to_analysis_record("an-1", live_record)

        live_record["ats_score"] = 40
        live_record["skills"].append("Java")

        self.assertEqual(bound["export_analysis_id"], "an-1")
        self.assertEqual(bound["ats_score"], 88)
        self.assertEqual(bound["skills"], ["Python"])

    def test_mismatched_record_id_raises_value_error(self):
        with self.assertRaises(ValueError):
            bind_export_to_analysis_record("an-1", {"analysis_id": "an-2", "ats_score": 50})


if __name__ == "__main__":
    unittest.main()
