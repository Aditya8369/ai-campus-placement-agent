"""Tests for utils.pdf_report_layout."""

import unittest

from utils.pdf_report_layout import PDF_PAGINATION_CSS, paginate_table_rows


class TestPDFReportLayout(unittest.TestCase):
    """Unit tests for multi-page PDF report readability."""

    def test_pdf_css_keeps_headings_with_content_and_repeats_table_headers(self):
        self.assertIn("break-after: avoid-page", PDF_PAGINATION_CSS)
        self.assertIn("display: table-header-group", PDF_PAGINATION_CSS)
        self.assertIn("break-inside: avoid", PDF_PAGINATION_CSS)

    def test_paginate_table_rows_repeats_headers_across_pages(self):
        rows = [[f"Skill {i}", "Matched"] for i in range(45)]
        pages = paginate_table_rows(["Skill", "Status"], rows, rows_per_page=20)
        self.assertEqual(len(pages), 3)
        for page in pages:
            self.assertEqual(page["headers"], ["Skill", "Status"])
        self.assertEqual(len(pages[0]["rows"]), 20)
        self.assertEqual(len(pages[2]["rows"]), 5)


if __name__ == "__main__":
    unittest.main()
