"""
Unit and integration tests for Reading Comfort & Dyslexia Typography Controls (#1223).
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow running pure-Python tests cleanly in environments without python-dotenv.
if "dotenv" not in sys.modules:
    try:
        import dotenv  # type: ignore  # noqa: F401
    except ImportError:
        stub_dotenv = types.ModuleType("dotenv")
        stub_dotenv.load_dotenv = lambda *args, **kwargs: False
        sys.modules["dotenv"] = stub_dotenv

try:
    import flask  # type: ignore  # noqa: F401
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

try:
    from bs4 import BeautifulSoup  # type: ignore
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False

HAS_NODE = shutil.which("node") is not None

from db.migrations import _migration_022_reading_comfort_preferences
from utils.reading_comfort_service import (
    FONT_SIZE_STEPS,
    get_reading_preferences,
    normalize_reading_preferences,
    save_reading_preferences,
)


class TestSelfHostedFontAndCSSVariables(unittest.TestCase):
    """Validates self-hosted font assets, OFL license, CSS variables, and overflow protections."""

    def test_self_hosted_opendyslexic_fonts_and_license_exist(self) -> None:
        fonts_dir = PROJECT_ROOT / "static" / "fonts" / "opendyslexic"
        reg_font = fonts_dir / "OpenDyslexic-Regular.woff2"
        bold_font = fonts_dir / "OpenDyslexic-Bold.woff2"
        license_file = fonts_dir / "LICENSE.txt"

        self.assertTrue(reg_font.is_file())
        self.assertTrue(bold_font.is_file())
        self.assertTrue(license_file.is_file())

        self.assertEqual(reg_font.read_bytes()[:4], b"wOF2")
        self.assertEqual(bold_font.read_bytes()[:4], b"wOF2")
        self.assertIn("SIL OPEN FONT LICENSE Version 1.1", license_file.read_text(encoding="utf-8"))

    def test_style_css_declares_local_font_face_variables_and_overflow_guards(self) -> None:
        css_text = (PROJECT_ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
        self.assertIn("@font-face", css_text)
        self.assertIn("/static/fonts/opendyslexic/OpenDyslexic-Regular.woff2", css_text)
        self.assertIn("/static/fonts/opendyslexic/OpenDyslexic-Bold.woff2", css_text)
        self.assertIn("--reading-root-font-size", css_text)
        self.assertIn("--reading-line-height", css_text)
        self.assertIn("--reading-letter-spacing", css_text)
        self.assertIn("--reading-font-family", css_text)
        self.assertIn("overflow-x: clip", css_text)
        self.assertIn("overflow-wrap: anywhere", css_text)


class TestReadingComfortServiceAndPersistence(unittest.TestCase):
    """Tests preference normalization across 4 steps and per-user SQLite persistence."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "reading_comfort_test.db")
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        cur = self.conn.cursor()
        _migration_022_reading_comfort_preferences(cur)
        _migration_022_reading_comfort_preferences(cur)
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_normalize_supports_four_font_steps_and_clamps_bounds(self) -> None:
        self.assertEqual(sorted(FONT_SIZE_STEPS.keys()), [1, 2, 3, 4])

        largest = normalize_reading_preferences({
            "font_size_step": 99,
            "line_spacing": 2.0,
            "letter_spacing": 0.08,
            "dyslexic_font": "true",
        })
        self.assertEqual(largest["font_size_step"], 4)
        self.assertEqual(largest["font_size_px"], 20)
        self.assertEqual(largest["css_vars"]["--reading-root-font-size"], "20px")
        self.assertEqual(largest["css_vars"]["--reading-line-height"], "2.0")
        self.assertEqual(largest["css_vars"]["--reading-letter-spacing"], "0.08em")
        self.assertTrue(largest["dyslexic_font"])
        self.assertIn("OpenDyslexic", largest["css_vars"]["--reading-font-family"])

        smallest = normalize_reading_preferences({"font_size_step": 0})
        self.assertEqual(smallest["font_size_step"], 1)
        self.assertEqual(smallest["font_size_px"], 14)

    def test_preferences_persist_per_user_and_isolate_accounts(self) -> None:
        default_prefs = get_reading_preferences("stu_alpha", conn=self.conn)
        self.assertEqual(default_prefs["font_size_step"], 2)
        self.assertFalse(default_prefs["dyslexic_font"])

        save_reading_preferences(
            "stu_alpha",
            {
                "font_size_step": 4,
                "line_spacing": 2.0,
                "letter_spacing": 0.05,
                "dyslexic_font": True,
            },
            conn=self.conn,
        )

        loaded_alpha = get_reading_preferences("stu_alpha", conn=self.conn)
        self.assertEqual(loaded_alpha["font_size_step"], 4)
        self.assertEqual(loaded_alpha["line_spacing"], 2.0)
        self.assertEqual(loaded_alpha["letter_spacing"], 0.05)
        self.assertTrue(loaded_alpha["dyslexic_font"])

        loaded_beta = get_reading_preferences("stu_beta", conn=self.conn)
        self.assertEqual(loaded_beta["font_size_step"], 2)
        self.assertFalse(loaded_beta["dyslexic_font"])


@unittest.skipUnless(HAS_BS4, "BeautifulSoup required for panel template validation")
class TestReadingComfortPanelUI(unittest.TestCase):
    """Validates settings panel controls and inclusion across shared layouts."""

    def test_panel_contains_all_four_controls_and_reset(self) -> None:
        panel_html = (PROJECT_ROOT / "templates" / "_reading_comfort_panel.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(panel_html, "html.parser")
        self.assertIsNotNone(soup.find(id="readingComfortPanel"))
        step_buttons = soup.find_all("button", class_="rc-font-step-btn")
        self.assertEqual([b.get("data-font-step") for b in step_buttons], ["1", "2", "3", "4"])
        self.assertIsNotNone(soup.find(id="rcPanelLineSpacing"))
        self.assertIsNotNone(soup.find(id="rcPanelLetterSpacing"))
        self.assertIsNotNone(soup.find(id="rcPanelDyslexicToggle"))
        self.assertIsNotNone(soup.find(class_="rc-reset-btn"))
        self.assertIsNotNone(soup.find(class_="rc-preview-box"))

    def test_templates_include_script_and_panel(self) -> None:
        for rel in ("templates/base.html", "templates/index.html", "templates/dashboard.html"):
            content = (PROJECT_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("js/reading_comfort.js", content, f"{rel} missing reading_comfort.js")
            self.assertIn("_reading_comfort_panel.html", content, f"{rel} missing panel partial")


@unittest.skipUnless(HAS_NODE, "Node.js required for client JS unit check")
class TestReadingComfortClientScript(unittest.TestCase):
    """Verifies static/js/reading_comfort.js applies CSS vars and persists via localStorage."""

    def test_client_js_applies_css_variables_and_persists_local_storage(self) -> None:
        js_path = PROJECT_ROOT / "static" / "js" / "reading_comfort.js"
        script = f"""
const store = {{}};
globalThis.localStorage = {{
  getItem: (k) => (k in store ? store[k] : null),
  setItem: (k, v) => {{ store[k] = String(v); }},
}};
const cssVars = {{}};
const attrs = {{}};
globalThis.document = {{
  documentElement: {{
    style: {{ setProperty: (k, v) => {{ cssVars[k] = v; }} }},
    setAttribute: (k, v) => {{ attrs[k] = v; }},
  }},
  querySelectorAll: () => [],
  querySelector: () => null,
}};
const rc = require({json.dumps(str(js_path))});
const updated = rc.updatePreferences({{ font_size_step: 4, line_spacing: 2.0, letter_spacing: 0.08, dyslexic_font: true }}, true);
if (cssVars['--reading-root-font-size'] !== '20px') throw new Error('Expected 20px font size');
if (cssVars['--reading-line-height'] !== '2') throw new Error('Expected line height 2');
if (cssVars['--reading-letter-spacing'] !== '0.08em') throw new Error('Expected letter spacing 0.08em');
if (!cssVars['--reading-font-family'].includes('OpenDyslexic')) throw new Error('Expected OpenDyslexic font family');
const reloaded = rc.loadStoredPreferences();
if (reloaded.font_size_step !== 4 || !reloaded.dyslexic_font) throw new Error('localStorage roundtrip failed');
console.log('NODE_RC_OK');
"""
        proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("NODE_RC_OK", proc.stdout)


@unittest.skipUnless(HAS_FLASK, "Flask is required for route integration tests")
class TestReadingComfortRoutes(unittest.TestCase):
    """Tests GET/POST /api/preferences/reading-comfort for logged-out and signed-in users."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "reading_routes.db")

        import utils.database as db_mod
        from routes.auth import auth_bp

        self._orig_db_path = db_mod.DATABASE_PATH
        db_mod.DATABASE_PATH = self.db_path
        db_mod.init_database()

        self.app = flask.Flask(__name__)
        self.app.secret_key = "test-secret"
        self.app.register_blueprint(auth_bp)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        import utils.database as db_mod
        db_mod.DATABASE_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def test_logged_out_and_authenticated_persistence(self) -> None:
        anon_resp = self.client.post(
            "/api/preferences/reading-comfort",
            json={"font_size_step": 3, "line_spacing": 1.8, "letter_spacing": 0.02, "dyslexic_font": True},
        )
        self.assertEqual(anon_resp.status_code, 200)
        anon_data = anon_resp.get_json()
        self.assertFalse(anon_data["persisted_to_user"])
        self.assertEqual(anon_data["preferences"]["font_size_step"], 3)

        with self.client.session_transaction() as sess:
            sess["user_id"] = "student_rc_1"

        auth_post = self.client.post(
            "/api/preferences/reading-comfort",
            json={"font_size_step": 4, "line_spacing": 2.0, "letter_spacing": 0.08, "dyslexic_font": True},
        )
        self.assertEqual(auth_post.status_code, 200)
        auth_data = auth_post.get_json()
        self.assertTrue(auth_data["authenticated"])
        self.assertTrue(auth_data["persisted_to_user"])

        auth_get = self.client.get("/api/preferences/reading-comfort")
        self.assertEqual(auth_get.status_code, 200)
        self.assertEqual(auth_get.get_json()["preferences"]["font_size_step"], 4)


if __name__ == "__main__":
    unittest.main()
