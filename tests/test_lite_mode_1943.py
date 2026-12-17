"""Tests for Issue #1943: Lite mode toggle, persistence, slow-network prompt, and CSS/script disabling."""

import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestLiteMode(unittest.TestCase):
    def test_lite_mode_script_supports_persistence_and_slow_connection_detection(self):
        js_src = (REPO_ROOT / "static" / "js" / "lite_mode.js").read_text(encoding="utf-8")
        self.assertIn("placement_lite_mode_v1", js_src)
        self.assertIn("localStorage", js_src)
        self.assertIn("sessionStorage", js_src)
        self.assertIn("isSlowConnection", js_src)
        self.assertIn("saveData", js_src)
        self.assertIn('"slow-2g"', js_src)
        self.assertIn('"2g"', js_src)
        self.assertIn('"3g"', js_src)
        self.assertIn("downlink", js_src)
        self.assertIn("liteModeSuggestionBanner", js_src)
        self.assertIn("btnEnableLiteFromBanner", js_src)
        self.assertIn("window.__LITE_MODE__", js_src)
        self.assertIn("data-lite-mode", js_src)
        self.assertIn("lite-mode", js_src)

    def test_css_disables_blur_and_decorative_animations_under_lite_mode(self):
        css_src = (REPO_ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
        self.assertIn(':root[data-lite-mode="true"]', css_src)
        self.assertIn("html.lite-mode", css_src)
        self.assertIn("backdrop-filter: none !important;", css_src)
        self.assertIn("-webkit-backdrop-filter: none !important;", css_src)
        self.assertIn("animation: none !important;", css_src)
        self.assertIn("transition: none !important;", css_src)
        self.assertIn("filter: none !important;", css_src)

    def test_navigation_and_settings_toggles_present_across_templates(self):
        for rel in (
            "templates/base.html",
            "templates/index.html",
            "templates/dashboard.html",
            "templates/profile.html",
        ):
            src = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("js/lite_mode.js", src, f"{rel} missing lite_mode.js")
            self.assertIn("lite-mode-toggle-btn", src, f"{rel} missing nav Lite mode toggle")

        panel_src = (REPO_ROOT / "templates" / "_reading_comfort_panel.html").read_text(encoding="utf-8")
        self.assertIn('id="liteModeSwitch"', panel_src)
        self.assertIn("lite-mode-switch", panel_src)

    def test_optional_scripts_are_guarded_under_lite_mode(self):
        for rel in ("templates/base.html", "templates/index.html", "templates/dashboard.html"):
            src = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("!window.__LITE_MODE__", src, f"{rel} missing optional-script Lite mode guard")
            self.assertIn("js/sw_update.js", src)
            self.assertIn("glossary_tooltips.js", src)

        glossary_src = (REPO_ROOT / "static" / "js" / "glossary_tooltips.js").read_text(encoding="utf-8")
        sw_src = (REPO_ROOT / "static" / "js" / "sw_update.js").read_text(encoding="utf-8")
        self.assertIn("window.__LITE_MODE__", glossary_src)
        self.assertIn("window.__LITE_MODE__", sw_src)


if __name__ == "__main__":
    unittest.main()
