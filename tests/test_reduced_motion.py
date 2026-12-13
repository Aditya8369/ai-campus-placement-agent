"""
Unit tests verifying OS prefers-reduced-motion support across static/css/style.css,
templates/dashboard.html, and templates/interview.html (#1495).
"""

import re
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestReducedMotionSupport1495(unittest.TestCase):
    def setUp(self):
        self.style_css = (PROJECT_ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
        self.dashboard_html = (PROJECT_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.interview_html = (PROJECT_ROOT / "templates" / "interview.html").read_text(encoding="utf-8")

    def test_style_css_applies_prefers_reduced_motion_globally_without_app_body_only_scope(self):
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.style_css)
        self.assertNotIn(".app-body *,\n  .app-body *::before", self.style_css)

        match = re.search(
            r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{([\s\S]*?)\n\}",
            self.style_css,
        )
        self.assertIsNotNone(match, "Expected @media (prefers-reduced-motion: reduce) block")
        block = match.group(1)

        for token in (
            "scroll-behavior: auto !important",
            "animation-duration: 0.001ms !important",
            "animation-delay: 0s !important",
            "animation-iteration-count: 1 !important",
            "transition-duration: 0.001ms !important",
            "transition-delay: 0s !important",
            ".fade-in",
            ".recording-dot",
            ".voice-waveform.active .wave-bar",
            ".avatar-circle.speaking",
            "#cameraEyeReticle",
            ".progress-bar-animated",
            ".kpi-tile:hover",
            "animation: none !important",
        ):
            self.assertIn(token, block)

        # Ensure positioning transforms (e.g. translate(-50%, -50%), rotate(-90deg), offscreen drawer) are not broken
        self.assertNotRegex(block, r"(?m)^\s*\*[^}]*?transform:\s*none")
        self.assertNotIn(".drawer-mobile", block)

    def test_manual_reduced_motion_selectors_also_supported(self):
        self.assertIn(':root[data-reduced-motion="true"]', self.style_css)
        self.assertIn("html.reduced-motion", self.style_css)

    def test_dashboard_and_interview_templates_link_style_css_and_detect_reduced_motion(self):
        for name, html in (("dashboard.html", self.dashboard_html), ("interview.html", self.interview_html)):
            with self.subTest(template=name):
                self.assertIn("css/style.css", html)
                self.assertIn("(prefers-reduced-motion: reduce)", html)
                self.assertIn("data-reduced-motion", html)


if __name__ == "__main__":
    unittest.main()
