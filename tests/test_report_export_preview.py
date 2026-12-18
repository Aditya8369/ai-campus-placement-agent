"""Tests for utils.report_export_preview."""

import unittest

from utils.report_export_preview import ReportExportPreview, build_report_export_preview


class TestReportExportPreview(unittest.TestCase):
    """Unit tests for report export preview before downloading."""

    def test_preview_summarizes_analysis_id_format_and_sections(self):
        preview = build_report_export_preview(
            {
                "analysis_id": "an-42",
                "target_role": "Backend Engineer",
                "target_company": "Acme",
                "ats_score": 84,
                "summary": "Strong Python fit.",
                "strengths": ["Python"],
            },
            export_format="pdf",
        )
        self.assertIsInstance(preview, ReportExportPreview)
        self.assertEqual(preview.analysis_id, "an-42")
        self.assertEqual(preview.export_format, "pdf")
        self.assertEqual(preview.included_sections, ["ats_score", "summary", "strengths"])
        self.assertTrue(preview.can_proceed)
        self.assertTrue(preview.can_cancel)


if __name__ == "__main__":
    unittest.main()
