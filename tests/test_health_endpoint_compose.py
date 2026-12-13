"""
Tests for GET /health, DB connectivity check, secret/Gemini isolation, and docker-compose.yml healthcheck (#1493).
Works both with full Flask runtime (CI) and offline unittest environments.
"""

import ast
import importlib.util
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

HAS_FLASK = importlib.util.find_spec("flask") is not None


def _load_health_functions_offline():
    """Compile _scrub_health_error and health_check directly from routes/api.py when Flask is absent."""
    api_src = (PROJECT_ROOT / "routes" / "api.py").read_text(encoding="utf-8")
    tree = ast.parse(api_src, filename=str(PROJECT_ROOT / "routes" / "api.py"))
    selected = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in ("_scrub_health_error", "health_check")
    ]
    for node in selected:
        if node.name == "health_check":
            node.decorator_list = []

    mod_ast = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod_ast)

    if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
        dotenv_stub = types.ModuleType("dotenv")
        dotenv_stub.load_dotenv = lambda *a, **kw: None
        sys.modules["dotenv"] = dotenv_stub

    if "flask" not in sys.modules:
        flask_stub = types.ModuleType("flask")
        flask_stub.has_request_context = lambda: False
        flask_stub.session = {}
        flask_stub.g = types.SimpleNamespace()
        flask_stub.request = types.SimpleNamespace(path="/health", headers={}, args={})
        sys.modules["flask"] = flask_stub

    import config  # noqa: E402

    ns = {
        "os": os,
        "re": re,
        "time": time,
        "config": config,
        "request": types.SimpleNamespace(path="/health"),
        "jsonify": lambda payload: payload,
        "get_db_connection": lambda: sqlite3.connect(":memory:"),
    }
    exec(compile(mod_ast, str(PROJECT_ROOT / "routes" / "api.py"), "exec"), ns)
    return ns, config


class TestHealthEndpointAndDockerCompose1493(unittest.TestCase):
    def test_docker_compose_defines_healthcheck_using_health_endpoint(self):
        compose = (PROJECT_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn("healthcheck:", compose)
        self.assertIn("/health", compose)
        self.assertNotIn("http://localhost:5000/'", compose)
        self.assertIn("interval:", compose)
        self.assertIn("timeout:", compose)
        self.assertIn("retries:", compose)

    def test_health_endpoint_success_checks_db_without_calling_gemini_or_leaking_secrets(self):
        secret_key = "AIzaSyFakeHealthSecretKey1234567890ABCDEF"
        if HAS_FLASK:
            import config
            from app import app
            from utils.llm import gemini_provider

            app.config["TESTING"] = True
            with patch.object(config, "GEMINI_API_KEY", secret_key), patch.object(
                gemini_provider, "build_gemini_client", side_effect=AssertionError("Gemini must not be called by /health")
            ), patch.object(
                gemini_provider.GeminiProvider, "generate_text", side_effect=AssertionError("Gemini must not be called by /health")
            ), patch.object(
                gemini_provider.GeminiProvider, "generate_json", side_effect=AssertionError("Gemini must not be called by /health")
            ), app.test_client() as client:
                res = client.get("/health")
                self.assertEqual(res.status_code, 200)
                data = res.get_json()
                raw_body = res.get_data(as_text=True)
        else:
            ns, config = _load_health_functions_offline()
            from utils.llm import gemini_provider

            with tempfile.TemporaryDirectory() as tmp_dir, patch.object(
                config, "UPLOAD_FOLDER", tmp_dir
            ), patch.object(config, "REPORT_FOLDER", tmp_dir), patch.object(
                config, "GEMINI_API_KEY", secret_key
            ), patch.object(
                gemini_provider, "build_gemini_client", side_effect=AssertionError("Gemini must not be called by /health")
            ), patch.object(
                gemini_provider.GeminiProvider, "generate_text", side_effect=AssertionError("Gemini must not be called by /health")
            ), patch.object(
                gemini_provider.GeminiProvider, "generate_json", side_effect=AssertionError("Gemini must not be called by /health")
            ):
                data, code = ns["health_check"]()
                self.assertEqual(code, 200)
                raw_body = json.dumps(data)

        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["checks"]["database"]["status"], "healthy")
        self.assertEqual(data["checks"]["storage"]["status"], "healthy")
        self.assertNotIn(secret_key, raw_body)
        self.assertNotIn("AIzaSy", raw_body)

    def test_health_endpoint_returns_503_on_db_failure_and_redacts_secrets(self):
        secret_dsn = "postgresql://admin:SuperSecretPass99@db.internal:5432/prod_db"
        secret_key = "AIzaSyAnotherFakeSecretKey1234567890XYZ"

        def broken_db():
            raise RuntimeError(f"Connection failed for {secret_dsn} using {secret_key}")

        if HAS_FLASK:
            import app as app_module
            import config

            app_module.app.config["TESTING"] = True
            with patch.object(app_module, "get_db_connection", broken_db), patch.object(
                config, "GEMINI_API_KEY", secret_key
            ), app_module.app.test_client() as client:
                res = client.get("/health")
                self.assertEqual(res.status_code, 503)
                data = res.get_json()
                raw_body = res.get_data(as_text=True)
        else:
            ns, config = _load_health_functions_offline()
            ns["get_db_connection"] = broken_db
            with tempfile.TemporaryDirectory() as tmp_dir, patch.object(
                config, "UPLOAD_FOLDER", tmp_dir
            ), patch.object(config, "REPORT_FOLDER", tmp_dir), patch.object(
                config, "GEMINI_API_KEY", secret_key
            ):
                data, code = ns["health_check"]()
                self.assertEqual(code, 503)
                raw_body = json.dumps(data)

        self.assertEqual(data["status"], "degraded")
        self.assertEqual(data["checks"]["database"]["status"], "unhealthy")
        self.assertIn("Connection failed", data["checks"]["database"]["error"])
        self.assertNotIn("SuperSecretPass99", raw_body)
        self.assertNotIn(secret_key, raw_body)
        self.assertNotIn("AIzaSy", raw_body)
        self.assertIn("[REDACTED]", raw_body)

    def test_healthz_alias_retains_healthy_status_label(self):
        if HAS_FLASK:
            from app import app

            app.config["TESTING"] = True
            with app.test_client() as client:
                res = client.get("/healthz")
                self.assertEqual(res.status_code, 200)
                self.assertEqual(res.get_json()["status"], "healthy")
        else:
            ns, config = _load_health_functions_offline()
            ns["request"] = types.SimpleNamespace(path="/healthz")
            with tempfile.TemporaryDirectory() as tmp_dir, patch.object(
                config, "UPLOAD_FOLDER", tmp_dir
            ), patch.object(config, "REPORT_FOLDER", tmp_dir):
                data, code = ns["health_check"]()
                self.assertEqual(code, 200)
                self.assertEqual(data["status"], "healthy")


if __name__ == "__main__":
    unittest.main()
