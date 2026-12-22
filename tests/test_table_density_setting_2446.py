import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from utils.ui_density_service import (
    DEFAULT_TABLE_DENSITY,
    SESSION_TABLE_DENSITY_KEY,
    VALID_TABLE_DENSITIES,
    ensure_table_density_table,
    get_table_density_preference,
    normalize_table_density,
    set_table_density_preference,
    validate_table_density,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

try:
    from routes import create_app  # type: ignore

    _HAS_FLASK_APP = True
except Exception:
    create_app = None
    _HAS_FLASK_APP = False

try:
    import jinja2  # type: ignore

    _HAS_JINJA2 = True
except Exception:
    jinja2 = None
    _HAS_JINJA2 = False


class TestUiDensityService(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.db_path = self._tmp.name

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def test_validate_and_normalize_defaults_to_comfortable(self):
        self.assertEqual(DEFAULT_TABLE_DENSITY, "comfortable")
        self.assertEqual(VALID_TABLE_DENSITIES, ("comfortable", "compact"))

        self.assertEqual(validate_table_density("compact"), (True, "compact"))
        self.assertEqual(validate_table_density(" COMPACT "), (True, "compact"))
        self.assertEqual(validate_table_density("comfortable"), (True, "comfortable"))
        self.assertEqual(validate_table_density("dense"), (False, "comfortable"))
        self.assertEqual(validate_table_density(None), (False, "comfortable"))
        self.assertEqual(validate_table_density(123), (False, "comfortable"))

        self.assertEqual(normalize_table_density("compact"), "compact")
        self.assertEqual(normalize_table_density("invalid"), "comfortable")
        self.assertEqual(normalize_table_density(""), "comfortable")

    def test_default_preference_unchanged_when_unset(self):
        with self._connect() as conn:
            ensure_table_density_table(conn)
            self.assertEqual(
                get_table_density_preference(student_id="stu-default", conn=conn),
                "comfortable",
            )
            self.assertEqual(
                get_table_density_preference(student_id=None, session_store={}, conn=conn),
                "comfortable",
            )

    def test_persists_per_student_across_sessions_and_isolates_students(self):
        session_a = {}
        with self._connect() as conn:
            res_a = set_table_density_preference(
                "compact",
                student_id="student_a",
                session_store=session_a,
                conn=conn,
            )
        self.assertEqual(res_a, {"table_density": "compact", "persisted_to_db": True})
        self.assertEqual(session_a[SESSION_TABLE_DENSITY_KEY], "compact")

        # Simulate brand-new empty session and fresh DB connection
        fresh_session_a = {}
        with self._connect() as conn:
            self.assertEqual(
                get_table_density_preference(
                    student_id="student_a",
                    session_store=fresh_session_a,
                    conn=conn,
                ),
                "compact",
            )
            self.assertEqual(
                get_table_density_preference(
                    student_id="student_b",
                    session_store={},
                    conn=conn,
                ),
                "comfortable",
            )

            set_table_density_preference("comfortable", student_id="student_a", conn=conn)
            self.assertEqual(
                get_table_density_preference(student_id="student_a", conn=conn),
                "comfortable",
            )

    def test_rejects_invalid_density_without_mutating_existing_choice(self):
        with self._connect() as conn:
            set_table_density_preference("compact", student_id="student_guard", conn=conn)
            with self.assertRaises(ValueError):
                set_table_density_preference("ultra-tight", student_id="student_guard", conn=conn)
            self.assertEqual(
                get_table_density_preference(student_id="student_guard", conn=conn),
                "compact",
            )


class TestTableDensityTemplatesAndAssets(unittest.TestCase):
    def test_css_rules_for_compact_mode_and_44px_mobile_touch_targets(self):
        css_text = (REPO_ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
        self.assertEqual(css_text.count("{"), css_text.count("}"))
        self.assertIn(':root[data-table-density="compact"] .table-density-target', css_text)
        self.assertIn("@media (max-width: 767.98px), (pointer: coarse)", css_text)
        self.assertIn("min-height: 44px;", css_text)
        self.assertIn("min-width: 44px;", css_text)

    def test_js_module_exists_and_meets_prettier_width_limit(self):
        js_path = REPO_ROOT / "static" / "js" / "table_density.js"
        self.assertTrue(js_path.exists())
        lines = js_path.read_text(encoding="utf-8").splitlines()
        long_lines = [(idx + 1, len(line)) for idx, line in enumerate(lines) if len(line) > 100]
        self.assertEqual(long_lines, [], f"Lines exceeding 100 chars: {long_lines}")

    def test_tracker_history_and_question_bank_wire_density_controls(self):
        expected_targets = {
            "templates/base.html": ["table_density.js", 'data-table-density="{{ table_density|default'],
            "templates/_reading_comfort_panel.html": ["panelTableDensitySelect", "table-density-select"],
            "templates/_table_density_toggle.html": ['data-density-choice="comfortable"', 'data-density-choice="compact"'],
            "templates/applications.html": ["table_density.js", "applicationsTable", "table-density-target", "_table_density_toggle.html"],
            "templates/application_stage_filters.html": ["stageHistoryTable", "table-density-target", "_table_density_toggle.html"],
            "templates/history.html": ["table_density.js", "historyGrid", "historyTable", "table-density-target", "_table_density_toggle.html"],
            "templates/interview_history.html": ["table_density.js", "scoreTrendTable", "pastAttemptsTable", "table-density-target", "_table_density_toggle.html"],
            "templates/interview_question_bank.html": ["table_density.js", "questionsContainer", "questionBankTable", "table-density-target", "_table_density_toggle.html"],
            "templates/aptitude.html": ["aptitudeHistoryTable", "table-density-target", "_table_density_toggle.html"],
        }
        for rel_path, markers in expected_targets.items():
            content = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
            for marker in markers:
                self.assertIn(marker, content, f"Missing {marker!r} in {rel_path}")

    @unittest.skipUnless(_HAS_JINJA2, "Jinja2 not installed")
    def test_touched_templates_parse_cleanly(self):
        env = jinja2.Environment()
        for rel_path in (
            "templates/base.html",
            "templates/_reading_comfort_panel.html",
            "templates/_table_density_toggle.html",
            "templates/applications.html",
            "templates/application_stage_filters.html",
            "templates/history.html",
            "templates/interview_history.html",
            "templates/interview_question_bank.html",
            "templates/aptitude.html",
        ):
            src = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
            env.parse(src, filename=rel_path)


@unittest.skipUnless(_HAS_FLASK_APP, "Flask app dependencies not installed in local interpreter")
class TestTableDensityRoutes(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.app = create_app({"TESTING": True, "DATABASE_PATH": self._tmp.name, "WTF_CSRF_ENABLED": False})
        self.client = self.app.test_client()

    def tearDown(self):
        if os.path.exists(self._tmp.name):
            os.unlink(self._tmp.name)

    def test_get_and_post_table_density_preference_persists_across_sessions(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "student_flask_1"

        res = self.client.get("/api/preferences/table-density")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["table_density"], "comfortable")

        res_post = self.client.post("/api/preferences/table-density", json={"table_density": "compact"})
        self.assertEqual(res_post.status_code, 200)
        self.assertEqual(res_post.get_json()["table_density"], "compact")

        # Fresh client simulating a new browser session for same student
        new_client = self.app.test_client()
        with new_client.session_transaction() as sess:
            sess["user_id"] = "student_flask_1"
        res_reloaded = new_client.get("/api/preferences/table-density")
        self.assertEqual(res_reloaded.status_code, 200)
        self.assertEqual(res_reloaded.get_json()["table_density"], "compact")

        # Invalid option returns 400
        res_bad = new_client.post("/api/preferences/table-density", json={"table_density": "giant"})
        self.assertEqual(res_bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()
