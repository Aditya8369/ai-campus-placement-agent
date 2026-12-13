"""
Tests for Copy-to-Clipboard Accessibility, Plain-Text Extraction & Fallback (#1245).
Verifies:
- `static/js/modules/utils.js` clipboard helpers & ES module exports
- Accessible labelled copy buttons in `templates/dashboard.html` and `templates/bullet_rewriter.html`
- Plain-text extraction stripping `.badge`/HTML labels, 2-second confirmation, screen-reader live region,
  and helpful permission-denied errors across dashboard, interview, and bullet rewriter JS
- Runs `tests/js/clipboard_copy.test.mjs` when Node.js is available
"""

import shutil
import subprocess
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class TestCopyToClipboardImplementation(unittest.TestCase):
    def test_utils_module_exports_accessible_clipboard_helpers(self):
        utils_text = (PROJECT_ROOT / "static" / "js" / "modules" / "utils.js").read_text(encoding="utf-8")
        for symbol in (
            "export function extractPlainText",
            "export function announceCopyStatus",
            "export async function writeToClipboard",
            "export async function copyWithFeedback",
            "export async function copyToClipboard",
            "NotAllowedError",
            "execCommand",
            "aria-live",
            "copySrLiveRegion",
            "2000",
        ):
            self.assertIn(symbol, utils_text)

    def test_dashboard_interview_and_bullet_rewriter_wire_copy_helpers(self):
        dashboard_js = (PROJECT_ROOT / "static" / "js" / "modules" / "dashboard.js").read_text(encoding="utf-8")
        self.assertIn("copyWithFeedback", dashboard_js)
        self.assertIn("extractPlainText", dashboard_js)
        self.assertIn("announceCopyStatus", dashboard_js)
        self.assertIn("permissionDenied", dashboard_js)
        self.assertIn("btn-copy-roadmap-item", dashboard_js)
        self.assertIn("btn-copy-feedback", dashboard_js)
        self.assertIn("2000", dashboard_js)

        interview_js = (PROJECT_ROOT / "static" / "js" / "modules" / "interview.js").read_text(encoding="utf-8")
        self.assertIn('btn-copy-feedback', interview_js)
        self.assertIn('aria-label="Copy feedback"', interview_js)
        self.assertIn('aria-label="Copy model STAR rewrite"', interview_js)
        self.assertIn('aria-label="Copy suggestion"', interview_js)

        rewriter_js = (PROJECT_ROOT / "static" / "js" / "bullet_rewriter.js").read_text(encoding="utf-8")
        self.assertIn('aria-label="Copy rewritten bullet', rewriter_js)
        self.assertIn("NotAllowedError", rewriter_js)
        self.assertIn("Clipboard permission denied", rewriter_js)
        self.assertIn("2000", rewriter_js)

    def test_templates_copy_buttons_are_keyboard_accessible_and_labelled(self):
        dash_html = (PROJECT_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(dash_html, "html.parser")

        copy_buttons = soup.select(
            ".btn-copy-suggestion, .btn-copy-text, .btn-copy-bullet-rewrite, .btn-copy-roadmap-item, .copy-week-btn"
        )
        self.assertGreaterEqual(len(copy_buttons), 10)

        for btn in copy_buttons:
            # Must be real <button> element (keyboard focusable) and have explicit accessible label or visible text
            self.assertEqual(btn.name, "button")
            aria_label = (btn.get("aria-label") or "").strip()
            visible_text = btn.get_text(" ", strip=True)
            self.assertTrue(
                bool(aria_label or visible_text),
                f"Copy button missing aria-label or text: {btn}",
            )

        # Ensure roadmap items & interview questions also include copy triggers
        self.assertIsNotNone(soup.select_one("#roadmapAccordion .btn-copy-roadmap-item"))
        self.assertIsNotNone(soup.select_one("#section-content-interview_questions .btn-copy-suggestion"))

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed in offline test environment")
    def test_node_mocked_clipboard_suite(self):
        proc = subprocess.run(
            ["node", "--test", "tests/js/clipboard_copy.test.mjs"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"{proc.stdout}\n{proc.stderr}")


if __name__ == "__main__":
    unittest.main()
