"""
Offline tests verifying interview chat accessibility and keyboard usability (#1494):
- Dedicated external aria-live announcer (#interviewLiveAnnouncer) outside #chatContainer
- Enter submits non-empty message while Shift+Enter inserts a newline
- Focus returns to #answerInput after submitting/advancing to next question
- Templates pass WCAG accessibility checks and score >= 0.90 in Lighthouse CI evaluator
"""

import re
import sys
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.accessibility_audit import audit_html_accessibility  # noqa: E402
from utils.lighthouse_ci import _evaluate_accessibility  # noqa: E402


def _strip_jinja(html_text: str) -> str:
    cleaned = re.sub(r"\{\%.*?\%\}", "", html_text, flags=re.DOTALL)
    return re.sub(r"\{\{.*?\}\}", "sample", cleaned)


class TestInterviewAccessibilityKeyboard1494(unittest.TestCase):
    def setUp(self):
        self.template_html = (PROJECT_ROOT / "templates" / "interview.html").read_text(encoding="utf-8")
        self.interview_js = (PROJECT_ROOT / "static" / "js" / "modules" / "interview.js").read_text(encoding="utf-8")
        self.script_js = (PROJECT_ROOT / "static" / "js" / "script.js").read_text(encoding="utf-8")

    def test_aria_live_announcer_is_outside_chat_container_and_configured(self):
        soup = BeautifulSoup(_strip_jinja(self.template_html), "html.parser")
        announcer = soup.find(id="interviewLiveAnnouncer")
        chat_container = soup.find(id="chatContainer")

        self.assertIsNotNone(announcer)
        self.assertIsNotNone(chat_container)
        self.assertEqual(announcer.get("aria-live"), "polite")
        self.assertEqual(announcer.get("aria-atomic"), "true")
        self.assertIsNone(chat_container.find(id="interviewLiveAnnouncer"))

    def test_keyboard_enter_submit_shift_enter_newline_and_focus_return_in_js(self):
        self.assertIn("Shift+Enter", self.template_html)
        for js_src in (self.interview_js, self.script_js):
            self.assertIn('e.key === "Enter" && !e.shiftKey', js_src)
            self.assertIn("announceToScreenReader", js_src)
            self.assertIn("answerInput.focus", js_src)

    def test_interview_template_passes_wcag_audit_and_lighthouse_a11y_budget(self):
        cleaned = _strip_jinja(self.template_html)
        violations = audit_html_accessibility(cleaned, page_name="interview.html")
        self.assertEqual(violations, [], f"WCAG violations found: {violations}")

        soup = BeautifulSoup(cleaned, "html.parser")
        details = {"a11y_issues": []}
        score = _evaluate_accessibility(soup, details)
        self.assertEqual(details["a11y_issues"], [])
        self.assertGreaterEqual(score, 0.90)


if __name__ == "__main__":
    unittest.main()
