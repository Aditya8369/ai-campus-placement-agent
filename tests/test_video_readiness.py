"""Tests for client-side video interview readiness check, privacy, accessibility, and routes (#1134)."""

import importlib.util
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

HAS_FLASK = importlib.util.find_spec("flask") is not None


class TestVideoReadinessAssetsAndPrivacy(unittest.TestCase):
    """Verifies local-only media processing, accessibility markup, denied permission guidance, and nav links."""

    def test_template_has_accessibility_controls_and_permission_guidance(self):
        html = (REPO_ROOT / "templates" / "video_readiness.html").read_text(encoding="utf-8")
        self.assertIn('<a href="#main-content" class="skip-link">', html)
        self.assertIn('<main id="main-content" tabindex="-1"', html)
        self.assertIn('id="cameraPreview"', html)
        self.assertIn('role="progressbar"', html)
        self.assertIn('id="micMeterBar"', html)
        self.assertIn('id="permissionDeniedCard"', html)
        self.assertIn('aria-live="assertive"', html)
        self.assertIn("Chrome / Edge", html)
        self.assertIn("Firefox", html)
        self.assertIn("Safari", html)
        for keyword in ("Lighting", "Background", "Charging", "Backup Link"):
            self.assertIn(keyword, html)
        self.assertNotIn("<form", html.lower())

        # Every checklist checkbox and select must have an explicit label
        for field_id in ("cameraSelect", "micSelect", "chkLighting", "chkBackground", "chkCharging", "chkBackupLink", "chkDoNotDisturb"):
            self.assertRegex(html, re.compile(rf'<label[^>]+for="{field_id}"'))

    def test_client_script_never_uploads_or_records_media(self):
        js = (REPO_ROOT / "static" / "js" / "video_readiness.js").read_text(encoding="utf-8")
        self.assertIn("getUserMedia", js)
        self.assertIn("createAnalyser", js)
        self.assertIn("NotAllowedError", js)
        self.assertIn("NotFoundError", js)
        self.assertIn("NotReadableError", js)
        self.assertIn("pagehide", js)

        # Strict guarantee: no recording or outbound media upload calls exist
        for forbidden in ("MediaRecorder", "toDataURL", "toBlob", "XMLHttpRequest", "WebSocket", "method: \"POST\"", "method: 'POST'", "method: \"PUT\""):
            self.assertNotIn(forbidden, js)

    def test_navigation_and_permissions_policy_configured(self):
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        interview_html = (REPO_ROOT / "templates" / "interview.html").read_text(encoding="utf-8")
        init_py = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")

        self.assertIn("/video-readiness", index_html)
        self.assertIn("/video-readiness", interview_html)
        self.assertIn("camera=(self), microphone=(self)", init_py)


@unittest.skipUnless(HAS_FLASK, "Flask not installed in current Python environment")
class TestVideoReadinessRoutes(unittest.TestCase):
    """End-to-end Flask route tests for /video-readiness and /interview/readiness-check."""

    def test_readiness_routes_render_and_allow_self_media_policy(self):
        from app import app

        app.config["TESTING"] = True
        with app.test_client() as client:
            for path in ("/video-readiness", "/interview/readiness-check"):
                res = client.get(path)
                self.assertEqual(res.status_code, 200)
                body = res.get_data(as_text=True)
                self.assertIn("Video Interview Readiness Check", body)
                self.assertIn("video_readiness.js", body)
                self.assertIn("camera=(self), microphone=(self)", res.headers.get("Permissions-Policy", ""))


if __name__ == "__main__":
    unittest.main()
