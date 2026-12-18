"""Tests for serverless compatibility, configurable temp paths, UI notice, and docs (#2078)."""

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

try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

HAS_FLASK = importlib.util.find_spec("flask") is not None

import config  # noqa: E402
from utils.persistent_db import get_persistence_status  # noqa: E402


class TestServerlessSupport2078(unittest.TestCase):
    def test_serverless_detection_and_temp_defaults_with_configurable_overrides(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            base_dir = tmp_path / "repo"
            custom_upload = tmp_path / "custom_uploads"
            custom_db = tmp_path / "custom_db" / "app.db"

            # 1. Non-serverless defaults to base_dir
            local_paths = config.resolve_writable_paths(
                environ={},
                base_dir=base_dir,
                create_dirs=False,
            )
            self.assertFalse(local_paths["IS_SERVERLESS"])
            self.assertEqual(local_paths["UPLOAD_FOLDER"], base_dir / "uploads")
            self.assertEqual(local_paths["DATABASE_PATH"], base_dir / "placement_agent.db")

            # 2. Serverless defaults writable paths to system temp directory
            temp_root = Path(tempfile.gettempdir())
            serverless_paths = config.resolve_writable_paths(
                environ={"VERCEL": "1"},
                base_dir=base_dir,
                create_dirs=False,
            )
            self.assertTrue(serverless_paths["IS_SERVERLESS"])
            self.assertTrue(serverless_paths["USED_TEMP_FALLBACK"])
            self.assertTrue(
                str(serverless_paths["UPLOAD_FOLDER"]).startswith(str(temp_root)),
                f"Expected temp path prefix {temp_root}, got {serverless_paths['UPLOAD_FOLDER']}",
            )
            self.assertTrue(str(serverless_paths["DATABASE_PATH"]).startswith(str(temp_root)))

            # 3. Configurable overrides take precedence even on serverless
            override_paths = config.resolve_writable_paths(
                environ={
                    "VERCEL": "1",
                    "UPLOAD_FOLDER": str(custom_upload),
                    "DATABASE_PATH": str(custom_db),
                },
                base_dir=base_dir,
                create_dirs=True,
            )
            self.assertEqual(override_paths["UPLOAD_FOLDER"], custom_upload)
            self.assertEqual(override_paths["DATABASE_PATH"], custom_db)
            self.assertTrue(custom_upload.exists())
            self.assertTrue(custom_db.parent.exists())

            # 4. Read-only base directory falls back cleanly to temp directory
            with patch.object(Path, "mkdir", side_effect=[PermissionError("Read-only file system"), None, None, None, None]):
                fallback_paths = config.resolve_writable_paths(
                    environ={},
                    base_dir=base_dir,
                    create_dirs=True,
                )
            self.assertTrue(fallback_paths["USED_TEMP_FALLBACK"])
            self.assertTrue(str(fallback_paths["STORAGE_DIR"]).startswith(str(temp_root)))

    def test_persistence_status_triggers_clear_notice_when_ephemeral(self):
        with patch.dict(os.environ, {"VERCEL": "1"}, clear=False):
            os.environ.pop("DATABASE_URL", None)
            os.environ.pop("POSTGRES_URL", None)
            os.environ.pop("POSTGRES_PRISMA_URL", None)
            status = get_persistence_status()
            self.assertTrue(status["is_serverless"])
            self.assertFalse(status["is_persistent"])
            self.assertEqual(status["storage_mode"], "ephemeral_sqlite")
            self.assertEqual(status["recommended_mode"], "stateless_preview")
            self.assertIsNotNone(status["ephemeral_notice"])
            self.assertIn("ephemeral temporary storage", status["ephemeral_notice"].lower())
            self.assertIn("DATABASE_URL", status["ephemeral_notice"])

        with patch.dict(
            os.environ,
            {"VERCEL": "1", "DATABASE_URL": "postgresql://u:p@db.example.com:5432/app"},
            clear=False,
        ):
            pg_status = get_persistence_status()
            self.assertTrue(pg_status["is_persistent"])
            self.assertEqual(pg_status["storage_mode"], "persistent_postgres")
            self.assertIsNone(pg_status["ephemeral_notice"])

    def test_serverless_docs_and_notice_template_cover_required_guidance(self):
        docs_path = PROJECT_ROOT / "docs" / "SERVERLESS.md"
        self.assertTrue(docs_path.exists())
        docs_text = docs_path.read_text(encoding="utf-8")
        self.assertIn("What Works vs. What Does Not", docs_text)
        self.assertIn("Does not persist", docs_text)
        self.assertIn("DATABASE_URL", docs_text)
        self.assertIn("UPLOAD_FOLDER", docs_text)
        self.assertIn("Recommended Production Setup", docs_text)

        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        deploy_guide = (PROJECT_ROOT / "docs" / "DEPLOYMENT_GUIDE.md").read_text(encoding="utf-8")
        self.assertIn("docs/SERVERLESS.md", readme)
        self.assertIn("SERVERLESS.md", deploy_guide)

        banner_tpl = (PROJECT_ROOT / "templates" / "_persistence_notice_banner.html").read_text(
            encoding="utf-8"
        )
        self.assertIn("persistenceModeBanner", banner_tpl)
        self.assertIn("Ephemeral Preview Storage", banner_tpl)
        ann_tpl = (PROJECT_ROOT / "templates" / "announcement_banner.html").read_text(encoding="utf-8")
        self.assertIn("_persistence_notice_banner.html", ann_tpl)

    @unittest.skipUnless(HAS_FLASK, "Flask runtime required for UI banner and /health persistence test")
    def test_flask_renders_ephemeral_notice_and_health_status(self):
        from app import create_app

        app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
        client = app.test_client()

        with patch.dict(os.environ, {"VERCEL": "1"}, clear=False):
            os.environ.pop("DATABASE_URL", None)
            os.environ.pop("POSTGRES_URL", None)
            home = client.get("/")
            self.assertEqual(home.status_code, 200)
            self.assertIn("Ephemeral Preview Storage", home.get_data(as_text=True))

            health = client.get("/health")
            self.assertEqual(health.status_code, 200)
            payload = health.get_json()
            self.assertEqual(payload["checks"]["persistence"]["mode"], "ephemeral_sqlite")


if __name__ == "__main__":
    unittest.main()
