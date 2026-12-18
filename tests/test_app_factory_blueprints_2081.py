"""Tests verifying the application factory, 5 core blueprints, conftest factory fixtures, and CONTRIBUTING docs (#2081)."""

import ast
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

HAS_FLASK = importlib.util.find_spec("flask") is not None


class TestApplicationFactoryAndBlueprints2081(unittest.TestCase):
    def test_app_py_is_thin_entry_point_without_inline_routes(self):
        app_py_text = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("from routes import create_app", app_py_text)
        self.assertIn("app = create_app()", app_py_text)
        self.assertNotIn("@app.route(", app_py_text)
        self.assertNotIn("@app.cli.command(", app_py_text)

        tree = ast.parse(app_py_text, filename="app.py")
        # Only get_startup_debug_mode should be defined as a function in app.py
        top_funcs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        self.assertEqual(top_funcs, ["get_startup_debug_mode"])

    def test_five_core_blueprint_modules_and_extracted_routes_exist(self):
        expected_modules = {
            "resume": ("routes/resume.py", "resume_bp", ["/resume-builder", "/api/resume-builder/export-docx", "/api/feedback/section", "/api/feedback/summary"]),
            "interview": ("routes/interview.py", "interview_bp", ["/interview"]),
            "tracker": ("routes/tracker.py", "tracker_bp", ["/tracker"]),
            "practice": ("routes/practice.py", "practice_bp", ["/api/interview/practice/history"]),
            "admin": ("routes/admin.py", "admin_bp", ["/api/dev/reset-demo"]),
        }
        for bp_name, (rel_path, bp_var, expected_urls) in expected_modules.items():
            src = (PROJECT_ROOT / rel_path).read_text(encoding="utf-8")
            self.assertIn(f'{bp_var} = Blueprint("{bp_name}"', src)
            for url_path in expected_urls:
                self.assertIn(url_path, src, f"{rel_path} missing expected route {url_path}")

        reports_src = (PROJECT_ROOT / "routes" / "reports.py").read_text(encoding="utf-8")
        self.assertIn('"/outreach-generator"', reports_src)
        self.assertIn('"/api/generate-outreach"', reports_src)
        self.assertIn('endpoint="generate_outreach_without_analysis"', reports_src)

        init_src = (PROJECT_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        for bp_var in ("resume_bp", "interview_bp", "tracker_bp", "practice_bp", "admin_bp"):
            self.assertIn(f"app.register_blueprint({bp_var})", init_src)
        self.assertIn('@app.cli.command("reset-demo")', init_src)

    def test_conftest_uses_application_factory_fixtures(self):
        conftest_src = (PROJECT_ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
        self.assertIn("def app_factory(", conftest_src)
        self.assertIn("def app(app_factory):", conftest_src)
        self.assertIn("def client(app):", conftest_src)
        self.assertIn("from routes import create_app", conftest_src)

    def test_contributing_documents_where_new_routes_belong(self):
        contributing = (PROJECT_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertIn("create_app", contributing)
        self.assertIn("routes/resume.py", contributing)
        self.assertIn("routes/interview.py", contributing)
        self.assertIn("routes/tracker.py", contributing)
        self.assertIn("routes/practice.py", contributing)
        self.assertIn("routes/admin.py", contributing)
        self.assertIn("never add `@app.route(...)`", contributing)

    @unittest.skipUnless(HAS_FLASK, "Flask runtime required for live create_app() verification")
    def test_create_app_supports_isolated_configs_and_registers_all_blueprints(self):
        from app import create_app

        class CustomConfig:
            TESTING = True
            SECRET_KEY = "factory-class-config-secret-key-32-chars!"
            WTF_CSRF_ENABLED = False
            CUSTOM_FACTORY_FLAG = "class_mode"

        with tempfile.TemporaryDirectory() as tmp_dir:
            app_dict = create_app(
                {
                    "TESTING": True,
                    "SECRET_KEY": "factory-dict-config-secret-key-32-chars!!",
                    "WTF_CSRF_ENABLED": False,
                    "DATABASE_PATH": str(Path(tmp_dir) / "dict_test.db"),
                    "CUSTOM_FACTORY_FLAG": "dict_mode",
                }
            )
            app_obj = create_app(CustomConfig)

            self.assertEqual(app_dict.config["CUSTOM_FACTORY_FLAG"], "dict_mode")
            self.assertEqual(app_obj.config["CUSTOM_FACTORY_FLAG"], "class_mode")
            self.assertIsNot(app_dict, app_obj)

            for bp_name in ("resume", "interview", "tracker", "practice", "admin"):
                self.assertIn(bp_name, app_dict.blueprints)

            rules = {r.rule for r in app_dict.url_map.iter_rules()}
            for expected_rule in (
                "/analyze",
                "/api/resume/preview",
                "/resume-builder",
                "/api/resume-builder/export-docx",
                "/api/feedback/section",
                "/api/feedback/summary",
                "/api/interview/practice/history",
                "/outreach-generator",
                "/api/generate-outreach",
                "/api/dev/reset-demo",
            ):
                self.assertIn(expected_rule, rules)

            self.assertIn("reset-demo", app_dict.cli.commands)


if __name__ == "__main__":
    unittest.main()
