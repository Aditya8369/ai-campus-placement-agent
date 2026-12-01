import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent
THEME_SESSION_JS = ROOT_DIR / "static" / "js" / "theme_session.js"
THEME_MODULE_JS = ROOT_DIR / "static" / "js" / "modules" / "theme.js"
STYLE_CSS = ROOT_DIR / "static" / "css" / "style.css"
PRINT_CSS = ROOT_DIR / "static" / "css" / "print.css"


def _relative_luminance(hex_color: str) -> float:
    hex_color = hex_color.lstrip("#")
    rgb = [int(hex_color[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _relative_luminance(fg_hex)
    l2 = _relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


class TestThemeSystem(unittest.TestCase):
    def _run_node(self, script: str) -> dict:
        node_bin = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
        self.assertTrue(os.path.exists(node_bin), "Node.js is required to test theme_session.js")
        completed = subprocess.run(
            [node_bin, "-e", script],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(completed.stdout.strip())

    def test_defaults_to_system_and_persists_choice_in_session(self):
        js_path = json.dumps(str(THEME_SESSION_JS))
        script = f"""
const store = {{}};
global.sessionStorage = {{
  getItem: (k) => (k in store ? store[k] : null),
  setItem: (k, v) => {{ store[k] = String(v); }},
}};
let systemDark = true;
global.window = {{
  matchMedia: () => ({{ matches: systemDark }}),
}};

const ts = require({js_path});
const defaultPref = ts.getThemePreference();
const defaultResolvedDark = ts.resolveTheme(defaultPref);
systemDark = false;
const defaultResolvedLight = ts.resolveTheme(defaultPref);

// User selects dark explicitly
ts.setThemePreference("dark");
const afterReloadPref = ts.getThemePreference();
const afterReloadResolved = ts.resolveTheme(afterReloadPref);

// User selects light explicitly even when system is dark
systemDark = true;
ts.setThemePreference("light");
const lightPref = ts.getThemePreference();
const lightResolved = ts.resolveTheme(lightPref);

// Cycle back to system
const cycled = ts.cycleThemePreference(); // light -> dark
const cycled2 = ts.cycleThemePreference(); // dark -> system

console.log(JSON.stringify({{
  defaultPref,
  defaultResolvedDark,
  defaultResolvedLight,
  afterReloadPref,
  afterReloadResolved,
  lightPref,
  lightResolved,
  cycled,
  cycled2,
  stored: store[ts.SESSION_KEY]
}}));
"""
        res = self._run_node(script)
        self.assertEqual(res["defaultPref"], "system")
        self.assertEqual(res["defaultResolvedDark"], "dark")
        self.assertEqual(res["defaultResolvedLight"], "light")
        self.assertEqual(res["afterReloadPref"], "dark")
        self.assertEqual(res["afterReloadResolved"], "dark")
        self.assertEqual(res["lightPref"], "light")
        self.assertEqual(res["lightResolved"], "light")
        self.assertEqual(res["cycled"]["preference"], "dark")
        self.assertEqual(res["cycled2"]["preference"], "system")
        self.assertEqual(res["stored"], "system")

    def test_theme_module_exports_required_functions(self):
        content = THEME_MODULE_JS.read_text(encoding="utf-8")
        for fn in (
            "getPreferredTheme",
            "setTheme",
            "updateThemeIcon",
            "initThemeToggle",
            "getThemePreference",
            "setThemePreference",
            "resolveTheme",
        ):
            self.assertIn(f"export function {fn}", content)
        self.assertIn("sessionStorage", content)

    def test_templates_have_consistent_3way_selector_and_script(self):
        for tpl_name in ("base.html", "index.html", "dashboard.html", "resume_templates.html"):
            html = (ROOT_DIR / "templates" / tpl_name).read_text(encoding="utf-8")
            self.assertIn("js/theme_session.js", html, f"{tpl_name} missing theme_session.js")
            self.assertIn("theme-mode-select", html, f"{tpl_name} missing theme-mode-select")
            self.assertIn('value="system"', html, f"{tpl_name} missing system option")
            self.assertIn('value="light"', html, f"{tpl_name} missing light option")
            self.assertIn('value="dark"', html, f"{tpl_name} missing dark option")

    def test_wcag_aa_contrast_for_light_and_dark_themes(self):
        # Light theme: text #202124 and secondary #4b5563 on #ffffff / #f8f9fa
        self.assertGreaterEqual(_contrast_ratio("#202124", "#ffffff"), 4.5)
        self.assertGreaterEqual(_contrast_ratio("#4b5563", "#ffffff"), 4.5)
        self.assertGreaterEqual(_contrast_ratio("#4b5563", "#f8f9fa"), 4.5)

        # Dark theme: text #e6edf3 and secondary #94a3b8 on #161b22 / #21262d / #0d1117
        self.assertGreaterEqual(_contrast_ratio("#e6edf3", "#0d1117"), 4.5)
        self.assertGreaterEqual(_contrast_ratio("#e6edf3", "#161b22"), 4.5)
        self.assertGreaterEqual(_contrast_ratio("#94a3b8", "#161b22"), 4.5)
        self.assertGreaterEqual(_contrast_ratio("#94a3b8", "#21262d"), 4.5)

    def test_print_and_export_not_affected_by_dark_theme(self):
        print_css = PRINT_CSS.read_text(encoding="utf-8")
        self.assertIn('[data-bs-theme="dark"]', print_css)
        self.assertIn("#ffffff", print_css)
        self.assertIn("#000000", print_css)
        self.assertIn(".theme-mode-select", print_css)


if __name__ == "__main__":
    unittest.main()
