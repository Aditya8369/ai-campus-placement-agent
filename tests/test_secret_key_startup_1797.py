import logging
import os
import pathlib
import runpy
import secrets
import subprocess
import sys
import tempfile
import types
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG_SOURCE = REPO_ROOT / "config.py"
STRONG_KEY = "synthetic-only-7d49af208c5b6130f296eab84d19c067"


def _run_config_subprocess(tmp_dir: pathlib.Path, extra_env: dict, expected_key: str = STRONG_KEY):
    cfg_copy = tmp_dir / "config.py"
    cfg_copy.write_bytes(CONFIG_SOURCE.read_bytes())

    env = os.environ.copy()
    for k in ("FLASK_SECRET_KEY", "SECRET_KEY", "DEFAULT_SECRET_KEY", "FLASK_ENV", "APP_ENV", "VERCEL"):
        env.pop(k, None)
    env.update(extra_env)

    prog = (
        "import logging, runpy, sys, types; "
        "logging.basicConfig(level=logging.WARNING); "
        "sys.modules['dotenv'] = types.SimpleNamespace(load_dotenv=lambda: None); "
        "ns = runpy.run_path('config.py'); "
        f"assert ns['FLASK_SECRET_KEY'] == {repr(expected_key)}"
    )
    return subprocess.run(
        [sys.executable, "-c", prog],
        cwd=tmp_dir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


class SecretKeyStartupValidationIssue1797Tests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = pathlib.Path(self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_production_exits_on_missing_default_or_short_secret_key(self):
        prod_modes = [
            {"FLASK_ENV": "production"},
            {"APP_ENV": "production"},
            {"VERCEL": "1"},
        ]
        weak_keys = [
            None,
            "too-short-secret",
            "dev-secret-key-change-in-production",
            "dev-secret-key-12345",
            "change-this-to-a-random-secret-string",
            "a" * 40,
        ]
        for prod_env in prod_modes:
            for weak in weak_keys:
                vars_in = dict(prod_env)
                if weak is not None:
                    vars_in["SECRET_KEY"] = weak
                res = _run_config_subprocess(self.tmp_path, vars_in)
                self.assertNotEqual(res.returncode, 0, f"Expected failure for {prod_env} / {weak!r}")
                self.assertIn("Production requires", res.stderr)
                if weak and weak.strip():
                    self.assertNotIn(weak, res.stderr)

    def test_production_accepts_strong_32_byte_secret_key(self):
        generated = secrets.token_hex(32)
        for prod_env in ({"FLASK_ENV": "production"}, {"APP_ENV": "production"}, {"VERCEL": "1"}):
            res = _run_config_subprocess(
                self.tmp_path,
                {**prod_env, "SECRET_KEY": generated},
                expected_key=generated,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

    def test_development_mode_logs_warning_and_allows_startup(self):
        # Default fallback in development
        res_default = _run_config_subprocess(
            self.tmp_path,
            {"FLASK_ENV": "development"},
            expected_key="dev-secret-key-12345",
        )
        self.assertEqual(res_default.returncode, 0, res_default.stderr)
        self.assertIn("WARNING", res_default.stderr)
        self.assertIn("development mode", res_default.stderr.lower())

        # Short key in development logs warning without exiting
        res_short = _run_config_subprocess(
            self.tmp_path,
            {"APP_ENV": "development", "SECRET_KEY": "dev-short"},
            expected_key="dev-short",
        )
        self.assertEqual(res_short.returncode, 0, res_short.stderr)
        self.assertIn("WARNING", res_short.stderr)

        # Strong key in development emits no weak-key warning
        res_strong = _run_config_subprocess(
            self.tmp_path,
            {"FLASK_ENV": "development", "FLASK_SECRET_KEY": STRONG_KEY},
            expected_key=STRONG_KEY,
        )
        self.assertEqual(res_strong.returncode, 0, res_strong.stderr)
        self.assertNotIn("Weak or default FLASK_SECRET_KEY", res_strong.stderr)

    def test_validate_secret_key_helper_and_readme_docs(self):
        cfg_copy = self.tmp_path / "config.py"
        cfg_copy.write_bytes(CONFIG_SOURCE.read_bytes())
        orig_dotenv = sys.modules.get("dotenv")
        sys.modules["dotenv"] = types.SimpleNamespace(load_dotenv=lambda: None)
        try:
            ns = runpy.run_path(str(cfg_copy))
        finally:
            if orig_dotenv is None:
                sys.modules.pop("dotenv", None)
            else:
                sys.modules["dotenv"] = orig_dotenv

        validate_fn = ns["validate_secret_key"]
        test_logger = logging.getLogger("test_secret_1797")
        with self.assertLogs(test_logger, level="WARNING") as cm:
            validate_fn("short", is_production=False, target_logger=test_logger)
        self.assertTrue(any("development mode" in m.lower() for m in cm.output))

        with self.assertRaises(RuntimeError):
            validate_fn("dev-secret-key-change-in-production", is_production=True)

        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("secrets.token_hex(32)", readme)
        self.assertIn("openssl rand -hex 32", readme)


if __name__ == "__main__":
    unittest.main()
