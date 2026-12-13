"""
Tests for the browser print stylesheet (static/css/print.css):
- Scoped to @media print and linked with media="print" so screen appearance is unchanged
- Hides navigation and buttons while keeping section headers visible
- Avoids page breaks inside sections/cards/rows and keeps black-on-white text
- Prints link addresses via attr(href)
"""

import os
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestPrintStylesheet(unittest.TestCase):
    def test_print_css_rules_present_and_scoped_to_media_print(self):
        css_path = os.path.join(REPO_ROOT, "static", "css", "print.css")
        self.assertTrue(os.path.exists(css_path))
        with open(css_path, "r", encoding="utf-8") as f:
            css = f.read()

        self.assertIn("@media print", css)
        # Black-on-white readable text
        self.assertIn("color: #000000 !important;", css)
        self.assertIn("background: #ffffff !important;", css)
        # Hides nav and buttons
        self.assertIn("nav.navbar", css)
        self.assertIn("button:not(.accordion-button)", css)
        self.assertIn(".btn", css)
        # Avoids page breaks inside sections and keeps headings attached
        self.assertIn("break-inside: avoid !important;", css)
        self.assertIn("page-break-inside: avoid !important;", css)
        self.assertIn("break-after: avoid !important;", css)
        # Shows link addresses in printed version
        self.assertIn('content: " (" attr(href) ")";', css)
        self.assertIn('main a[href^="http"]:not(.btn):not(.nav-link)', css)

    def test_report_templates_link_print_css_with_media_print(self):
        for name in ("dashboard.html", "placement_report.html"):
            with open(os.path.join(REPO_ROOT, "templates", name), "r", encoding="utf-8") as f:
                html = f.read()
            self.assertIn("css/print.css", html, f"{name} missing print.css link")
            self.assertIn('media="print"', html, f"{name} missing media='print' attribute")


if __name__ == "__main__":
    unittest.main()
