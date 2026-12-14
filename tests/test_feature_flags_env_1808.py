"""Tests for environment-driven feature flags, nav hiding, 404 guards, and startup/admin visibility (#1808)."""

import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

HAS_REAL_FLASK = importlib.util.find_spec("flask") is not None


class _HttpAbort404(Exception):
    def __init__(self, code: int):
        self.code = code
        super().__init__(f"HTTP {code}")


def _ensure_optional_test_deps() -> None:
    """Install lightweight stubs only when optional runtime deps are absent locally."""
    if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
        dotenv_mod = types.ModuleType("dotenv")
        dotenv_mod.load_dotenv = lambda *args, **kwargs: None
        sys.modules["dotenv"] = dotenv_mod

    if not HAS_REAL_FLASK and "flask" not in sys.modules:
        class _StubFlaskModule(types.ModuleType):
            def __getattr__(self, _name):
                return lambda *args, **kwargs: None

        flask_mod = _StubFlaskModule("flask")
        flask_mod.session = {}

        def _stub_abort(code: int):
            raise _HttpAbort404(code)

        flask_mod.abort = _stub_abort
        sys.modules["flask"] = flask_mod


_ensure_optional_test_deps()

import config
from utils.database import init_db
from utils.feature_flags import (
    FeatureFlagService,
    REGISTERED_FLAGS,
    is_feature_enabled,
    log_feature_flags_startup_status,
    require_feature_flag,
)


class FeatureFlagsBehaviorTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "test_ff_1808.db")
        self._patches = [
            patch.object(config, "DATABASE_PATH", self.db_path),
            patch.object(config, "BASE_DIR", self._tmpdir.name),
        ]
        for p in self._patches:
            p.start()
        init_db()
        self.service = FeatureFlagService()

    def tearDown(self) -> None:
        for p in reversed(self._patches):
            p.stop()
        self._tmpdir.cleanup()

    def test_registered_flags_document_env_vars_and_boolean_defaults(self) -> None:
        self.assertGreaterEqual(len(REGISTERED_FLAGS), 8)
        for key, meta in REGISTERED_FLAGS.items():
            self.assertIn("env_var", meta)
            self.assertEqual(meta["env_var"], f"FEATURE_{key.upper()}")
            self.assertIsInstance(meta["default_enabled"], bool)
            self.assertTrue(meta.get("description"))

        # Boolean env parsing (true / false / 1 / 0)
        with patch.dict(
            os.environ,
            {
                "FEATURE_GITHUB_ANALYZER": "false",
                "FEATURE_MOCK_INTERVIEW_VOICE": "true",
                "FEATURE_INTERNSHIPS": "0",
                "FEATURE_GITHUB_PROJECT_ANALYSIS": "1",
            },
        ):
            self.assertFalse(self.service.is_enabled("github_analyzer"))
            self.assertTrue(self.service.is_enabled("mock_interview_voice"))
            self.assertFalse(self.service.is_enabled("internships"))
            self.assertTrue(self.service.is_enabled("github_project_analysis"))

        # Defaults restored when env overrides removed
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FEATURE_GITHUB_ANALYZER", None)
            os.environ.pop("FEATURE_MOCK_INTERVIEW_VOICE", None)
            self.assertTrue(self.service.is_enabled("github_analyzer"))
            self.assertFalse(self.service.is_enabled("mock_interview_voice"))

    def test_require_feature_flag_returns_404_when_disabled_and_allows_when_enabled(self) -> None:
        @require_feature_flag("github_analyzer")
        def sample_route():
            return "OK", 200

        with patch("utils.feature_flags.feature_flags", self.service):
            # Enabled by default
            self.assertEqual(sample_route(), ("OK", 200))

            # Disabled via environment variable -> 404
            with patch.dict(os.environ, {"FEATURE_GITHUB_ANALYZER": "false"}):
                if HAS_REAL_FLASK:
                    from app import app
                    from werkzeug.exceptions import NotFound

                    with app.test_request_context("/github-analyzer"):
                        with self.assertRaises(NotFound):
                            sample_route()
                else:
                    with self.assertRaises(_HttpAbort404) as ctx:
                        sample_route()
                    self.assertEqual(ctx.exception.code, 404)

    def test_startup_log_and_admin_template_list_flag_states(self) -> None:
        with patch("utils.feature_flags.feature_flags", self.service), patch.dict(
            os.environ, {"FEATURE_LINKEDIN_ANALYZER": "false"}
        ):
            with self.assertLogs("utils.feature_flags", level="INFO") as logs:
                states = log_feature_flags_startup_status()

            self.assertFalse(states["linkedin_analyzer"])
            self.assertTrue(states["github_analyzer"])
            log_text = "\n".join(logs.output)
            self.assertIn("linkedin_analyzer=OFF", log_text)
            self.assertIn("github_analyzer=ON", log_text)

        admin_html = (PROJECT_ROOT / "templates" / "admin_feature_flags.html").read_text(
            encoding="utf-8"
        )
        self.assertIn("Enabled", admin_html)
        self.assertIn("Disabled", admin_html)
        self.assertIn("f.env_var", admin_html)

    def test_navigation_template_guards_feature_links(self) -> None:
        index_html = (PROJECT_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        for flag_key, path in (
            ("github_analyzer", "/github-analyzer"),
            ("linkedin_analyzer", "/linkedin-analyzer"),
            ("internships", "/internships"),
            ("coding_practice", "/coding-practice"),
            ("interview_experiences", "/interview-experiences"),
            ("peer_leaderboard", "/leaderboard"),
        ):
            self.assertIn(f"is_feature_enabled('{flag_key}')", index_html)
            self.assertIn(path, index_html)

    @unittest.skipUnless(HAS_REAL_FLASK, "Full Flask client nav and 404 test runs when Flask is installed")
    def test_flask_routes_404_and_nav_hidden_when_disabled(self) -> None:
        from app import app

        app.config["TESTING"] = True
        with app.test_client() as client:
            with patch.dict(
                os.environ,
                {
                    "FEATURE_GITHUB_ANALYZER": "false",
                    "FEATURE_PEER_LEADERBOARD": "false",
                },
            ):
                home_disabled = client.get("/")
                self.assertEqual(home_disabled.status_code, 200)
                body_disabled = home_disabled.data.decode("utf-8")
                self.assertNotIn('href="/github-analyzer"', body_disabled)
                self.assertNotIn('href="/leaderboard"', body_disabled)

                self.assertEqual(client.get("/github-analyzer").status_code, 404)
                self.assertEqual(client.get("/leaderboard").status_code, 404)

            home_enabled = client.get("/")
            self.assertEqual(home_enabled.status_code, 200)
            body_enabled = home_enabled.data.decode("utf-8")
            self.assertIn('href="/github-analyzer"', body_enabled)
            self.assertIn('href="/leaderboard"', body_enabled)
            self.assertEqual(client.get("/github-analyzer").status_code, 200)
            self.assertEqual(client.get("/leaderboard").status_code, 200)


if __name__ == "__main__":
    unittest.main()
