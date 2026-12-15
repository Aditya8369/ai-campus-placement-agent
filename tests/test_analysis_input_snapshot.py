"""Tests for utils.analysis_input_snapshot."""

import unittest

from utils.analysis_input_snapshot import (
    AnalysisInputSnapshot,
    SnapshotComparison,
    attach_input_snapshot_to_result,
    compare_snapshot_with_current_inputs,
    create_input_snapshot,
    format_snapshot_label,
)


class TestAnalysisInputSnapshot(unittest.TestCase):
    """Unit tests for tying analysis results to exact input versions."""

    def test_identical_inputs_produce_same_version_id(self):
        snap_a = create_input_snapshot(
            resume_text="Python\r\nSQL",
            job_description="Backend Engineer",
            target_role="Backend Engineer",
            target_company="Acme",
            created_at=1000.0,
        )
        snap_b = create_input_snapshot(
            resume_text="  Python\nSQL  ",
            job_description="Backend Engineer",
            target_role="backend engineer",
            target_company="acme",
            created_at=2000.0,
        )
        self.assertIsInstance(snap_a, AnalysisInputSnapshot)
        self.assertEqual(snap_a.version_id, snap_b.version_id)
        self.assertEqual(snap_a.resume_hash, snap_b.resume_hash)

    def test_compare_detects_no_staleness_when_inputs_match(self):
        snap = create_input_snapshot(
            resume_text="Python, Flask",
            job_description="Build APIs",
            target_role="Backend Engineer",
            target_company="TechCorp",
        )
        comparison = compare_snapshot_with_current_inputs(
            snap,
            current_resume_text="Python, Flask",
            current_job_description="Build APIs",
            current_target_role="Backend Engineer",
            current_target_company="TechCorp",
        )
        self.assertIsInstance(comparison, SnapshotComparison)
        self.assertFalse(comparison.is_stale)
        self.assertEqual(comparison.changed_fields, [])
        self.assertEqual(comparison.warning_message, "")

    def test_compare_detects_modified_resume_and_role(self):
        snap = create_input_snapshot(
            resume_text="Python, Flask",
            job_description="Build APIs",
            target_role="Backend Engineer",
            target_company="TechCorp",
        )
        comparison = compare_snapshot_with_current_inputs(
            snap,
            current_resume_text="Python, Flask, Docker",
            current_job_description="Build APIs",
            current_target_role="Full Stack Engineer",
            current_target_company="TechCorp",
        )
        self.assertTrue(comparison.is_stale)
        self.assertEqual(comparison.changed_fields, ["resume_text", "target_role"])
        self.assertIn(snap.version_id, comparison.warning_message)
        self.assertIn("resume_text, target_role", comparison.warning_message)

    def test_compare_detects_modified_jd_and_company(self):
        snap = create_input_snapshot("Resume", "JD 1", "SDE", "CompA")
        comparison = compare_snapshot_with_current_inputs(snap, "Resume", "JD 2", "SDE", "CompB")
        self.assertTrue(comparison.is_stale)
        self.assertEqual(comparison.changed_fields, ["job_description", "target_company"])

    def test_attach_input_snapshot_to_result_adds_metadata(self):
        snap = create_input_snapshot("Python", "JD", "Data Analyst", "FinCorp")
        enriched = attach_input_snapshot_to_result({"ats_score": 88}, snap)
        self.assertEqual(enriched["ats_score"], 88)
        self.assertEqual(enriched["input_snapshot"]["version_id"], snap.version_id)
        self.assertEqual(enriched["analyzed_target"]["role"], "Data Analyst")
        self.assertEqual(enriched["analyzed_target"]["company"], "FinCorp")

    def test_format_snapshot_label_handles_defaults_and_values(self):
        snap = create_input_snapshot("Resume", "", "", "")
        label = format_snapshot_label(snap)
        self.assertIn("General Role @ Any Company", label)
        self.assertIn(snap.version_id[:8], label)

    def test_resume_preview_truncates_long_text(self):
        long_resume = "word " * 50
        snap = create_input_snapshot(long_resume)
        self.assertTrue(snap.resume_preview.endswith("..."))
        self.assertLessEqual(len(snap.resume_preview), 120)

    def test_comparison_to_dict_serialization(self):
        snap = create_input_snapshot("A", "B", "R", "C")
        comp = compare_snapshot_with_current_inputs(snap, "A2", "B", "R", "C")
        data = comp.to_dict()
        self.assertTrue(data["is_stale"])
        self.assertEqual(data["changed_fields"], ["resume_text"])

    def test_snapshot_registry_registers_and_checks_staleness(self):
        from utils.analysis_input_snapshot import InputSnapshotRegistry

        registry = InputSnapshotRegistry()
        snap = create_input_snapshot("Resume v1", "JD", "SDE", "Acme")
        registry.register("analysis-42", snap)

        self.assertEqual(registry.get("analysis-42"), snap)
        self.assertIsNone(registry.get("missing-id"))
        self.assertIsNone(registry.check_staleness("missing-id", "Resume v1"))

        stale = registry.check_staleness("analysis-42", "Resume v2", "JD", "SDE", "Acme")
        self.assertIsNotNone(stale)
        self.assertTrue(stale.is_stale)
        self.assertEqual(stale.changed_fields, ["resume_text"])

    def test_snapshot_registry_rejects_empty_analysis_id(self):
        from utils.analysis_input_snapshot import InputSnapshotRegistry

        registry = InputSnapshotRegistry()
        snap = create_input_snapshot("Resume")
        with self.assertRaises(ValueError):
            registry.register("  ", snap)


if __name__ == "__main__":
    unittest.main()
