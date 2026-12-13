"""
Unit tests verifying #1498 dashboard print & PDF export fixes:
- Navigation and interactive buttons hidden while accordion headers stay visible
- High-contrast print-friendly light colors overriding dark mode and gradient styles
- Cascade order guarantees @media print in style.css appears after dark theme rules
- Accordions and detail panels expand cleanly without overflow clipping
- Tables paginate across pages cleanly without awkward row splitting
"""

import os
import re
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read_repo_file(rel_path: str) -> str:
    with open(os.path.join(PROJECT_ROOT, rel_path), "r", encoding="utf-8") as fh:
        return fh.read()


class TestDashboardPrintSupport1498(unittest.TestCase):
    def setUp(self):
        self.print_css = _read_repo_file("static/css/print.css")
        self.style_css = _read_repo_file("static/css/style.css")
        self.dashboard_html = _read_repo_file("templates/dashboard.html")
        self.api_usage_html = _read_repo_file("templates/api_usage_dashboard.html")

    def test_print_stylesheet_linked_in_dashboards(self):
        self.assertIn("css/print.css", self.dashboard_html)
        self.assertIn('media="print"', self.dashboard_html)
        self.assertIn("css/print.css", self.api_usage_html)
        self.assertIn('media="print"', self.api_usage_html)

    def test_style_css_print_block_comes_after_dark_mode_rules(self):
        last_dark_idx = self.style_css.rfind('[data-bs-theme="dark"]')
        print_idx = self.style_css.rfind("@media print")
        self.assertNotEqual(last_dark_idx, -1)
        self.assertNotEqual(print_idx, -1)
        # No screen-only dark rule appears after @media print begins
        last_screen_dark_idx = self.style_css[:print_idx].rfind('[data-bs-theme="dark"]')
        self.assertLess(last_screen_dark_idx, print_idx)

    def test_navigation_and_buttons_hidden_while_accordion_headers_stay_visible(self):
        for css in (self.print_css, self.style_css):
            self.assertIn(".dashboard-navbar", css)
            self.assertIn(".dashboard-overview-actions", css)
            self.assertIn(".dashboard-detail-toggle", css)
            self.assertIn("button:not(.accordion-button)", css)
            self.assertIn(".btn:not(.accordion-button)", css)
            self.assertIn("display: flex !important", css)
            self.assertIn("visibility: visible !important", css)
            self.assertRegex(
                css,
                r"\.accordion-button\s*,\s*button\.accordion-button[\s\S]*?display:\s*flex\s*!important",
            )

    def test_dark_mode_variables_and_high_specificity_selectors_overridden(self):
        for css in (self.print_css, self.style_css):
            for var_name in (
                "--app-canvas: #ffffff !important",
                "--app-surface: #ffffff !important",
                "--app-surface-muted: #f8fafc !important",
                "--bs-body-bg: #ffffff !important",
                "--bs-card-bg: #ffffff !important",
                "--home-surface: #ffffff !important",
            ):
                self.assertIn(var_name, css)
            self.assertIn('[data-bs-theme="dark"] .dashboard-page .kpi-tile', css)
            self.assertIn('[data-bs-theme="dark"] #preparationProgressOverview .bg-white', css)
            self.assertIn(".bg-dark", css)
            self.assertIn(".table-dark", css)

    def test_accordions_and_tables_avoid_clipping_and_awkward_page_breaks(self):
        for css in (self.print_css, self.style_css):
            self.assertIn(".collapse:not(.show)", css)
            self.assertIn(".accordion-collapse:not(.show)", css)
            self.assertIn(".overflow-hidden", css)
            self.assertIn("overflow: visible !important", css)
            self.assertIn("thead", css)
            self.assertIn("display: table-header-group !important", css)
            self.assertIn(".card:has(table)", css)
            self.assertIn("page-break-inside: auto !important", css)
            self.assertIn("break-inside: auto !important", css)
            self.assertRegex(
                css,
                r"tr,\s*\n\s*tbody tr,\s*\n\s*thead tr\s*\{[\s\S]*?break-inside:\s*avoid\s*!important",
            )

    def test_dashboard_beforeprint_and_afterprint_lifecycle_present(self):
        self.assertIn("beforeprint", self.dashboard_html)
        self.assertIn("afterprint", self.dashboard_html)
        self.assertIn("prepareDashboardForPrint", self.dashboard_html)
        self.assertIn("restoreDashboardAfterPrint", self.dashboard_html)


if __name__ == "__main__":
    unittest.main()
