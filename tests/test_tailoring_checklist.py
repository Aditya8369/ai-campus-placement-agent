"""
Unit and integration tests for Job-Specific Resume Tailoring Checklist (#1225).
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow running pure-Python unit tests in minimal environments without optional packages.
if "dotenv" not in sys.modules:
    try:
        import dotenv  # type: ignore  # noqa: F401
    except ImportError:
        stub_dotenv = types.ModuleType("dotenv")
        stub_dotenv.load_dotenv = lambda *args, **kwargs: False
        sys.modules["dotenv"] = stub_dotenv

if "PyPDF2" not in sys.modules:
    try:
        import PyPDF2  # type: ignore  # noqa: F401
    except ImportError:
        stub_pypdf2 = types.ModuleType("PyPDF2")
        stub_pypdf2_errors = types.ModuleType("PyPDF2.errors")

        class _StubPdfReadError(Exception):
            pass

        class _StubPdfReader:
            def __init__(self, *args, **kwargs):
                self.pages = []

        stub_pypdf2.PdfReader = _StubPdfReader
        stub_pypdf2_errors.PdfReadError = _StubPdfReadError
        stub_pypdf2.errors = stub_pypdf2_errors
        sys.modules["PyPDF2"] = stub_pypdf2
        sys.modules["PyPDF2.errors"] = stub_pypdf2_errors

try:
    import flask  # type: ignore  # noqa: F401
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

try:
    import jinja2  # type: ignore
    from bs4 import BeautifulSoup  # type: ignore
    HAS_TEMPLATE_DEPS = True
except ImportError:
    HAS_TEMPLATE_DEPS = False

from db.migrations import _migration_022_resume_tailoring_checklist
from utils.basic_analysis_fallback import generate_basic_fallback_analysis
from utils.tailoring_checklist_service import (
    build_resume_tailoring_checklist,
    build_tailoring_checklist_for_analysis,
    generate_optional_wording_suggestion,
    get_completed_checklist_items,
    set_checklist_item_status,
)


SAMPLE_JD = """
Backend Software Engineer
Requirements:
- Strong experience with Python, Django, PostgreSQL, Docker, Kubernetes, and Redis.
- Build scalable REST APIs and automated CI/CD pipelines on AWS.
- Experience writing unit and integration tests with Pytest.
"""

SAMPLE_RESUME_NEEDS_TAILORING = """
Summary
Motivated computer science graduate seeking backend software engineering roles.

Education
B.Tech in Computer Science and Engineering
""" + " ".join(["Relevant academic coursework algorithms compilers databases networks"] * 18) + """

Technical Skills
Python, SQL, Git, HTML, CSS

Projects
Project 1: Desktop Expense Tracker
Built a local desktop expense calculator in C++ with file storage and menu prompts.

Project 2: Cloud API Platform
Built backend microservices in Python and Flask using Docker containers and PostgreSQL database with REST APIs.

Work Experience
Software Engineering Intern
Worked on internal tooling and bug fixes for web forms.
"""

SAMPLE_RESUME_WELL_TAILORED = """
Technical Skills
Python, Django, PostgreSQL, Docker, Kubernetes, Redis, AWS, CI/CD, Pytest, REST APIs

Projects
Project 1: Cloud API Platform
Engineered scalable Django and Python REST APIs backed by PostgreSQL and Redis in Docker and Kubernetes containers, reducing P95 latency by 35% and serving 12,000 daily requests.
Configured GitHub Actions CI/CD pipelines and Pytest suites achieving 92% test coverage on AWS.

Experience
Backend Intern
Scaled API gateway throughput by 40% across 3 microservices on AWS.
"""


class TestTailoringChecklistBuilder(unittest.TestCase):
    """Tests deterministic comparison rules against resume and JD fixtures."""

    def test_generates_concrete_ordered_edits_for_sample_fixture(self) -> None:
        checklist = build_resume_tailoring_checklist(
            SAMPLE_RESUME_NEEDS_TAILORING,
            SAMPLE_JD,
        )

        self.assertTrue(checklist["has_checklist"])
        items = checklist["items"]
        self.assertGreaterEqual(len(items), 4)

        # Priority ordering must be monotonically non-decreasing (1=high, 2=medium, 3=low)
        weights = [item["priority_weight"] for item in items]
        self.assertEqual(weights, sorted(weights))
        self.assertEqual([item["priority_rank"] for item in items], list(range(1, len(items) + 1)))

        action_types = {item["action_type"] for item in items}
        self.assertIn("add_keyword", action_types)
        self.assertIn("move_project_up", action_types)
        self.assertIn("shorten_section", action_types)
        self.assertIn("quantify_impact", action_types)

        keyword_items = [item for item in items if item["action_type"] == "add_keyword"]
        self.assertTrue(all(item["target_section"] for item in keyword_items))
        all_missing_targeted = {kw.lower() for item in keyword_items for kw in item["keywords"]}
        self.assertTrue(
            {"kubernetes", "redis", "django", "aws", "pytest"} & all_missing_targeted,
            f"Expected key missing JD skills in checklist, got {all_missing_targeted}",
        )

        move_items = [item for item in items if item["action_type"] == "move_project_up"]
        self.assertIn("Cloud API Platform", move_items[0]["title"])

        shorten_items = [item for item in items if item["action_type"] == "shorten_section"]
        self.assertEqual(shorten_items[0]["target_section"], "Education")

    def test_well_tailored_resume_skips_unnecessary_edits(self) -> None:
        checklist = build_resume_tailoring_checklist(
            SAMPLE_RESUME_WELL_TAILORED,
            SAMPLE_JD,
        )
        action_types = {item["action_type"] for item in checklist["items"]}
        self.assertNotIn("add_keyword", action_types)
        self.assertNotIn("move_project_up", action_types)
        self.assertNotIn("shorten_section", action_types)
        self.assertNotIn("quantify_impact", action_types)
        self.assertFalse(checklist["has_checklist"])

    def test_blank_inputs_return_empty_checklist(self) -> None:
        self.assertFalse(build_resume_tailoring_checklist("", SAMPLE_JD)["has_checklist"])
        self.assertFalse(build_resume_tailoring_checklist(SAMPLE_RESUME_NEEDS_TAILORING, "")["has_checklist"])

    def test_optional_wording_suggestion_works_without_ai_key(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            resp = generate_optional_wording_suggestion(
                action_type="add_keyword",
                title="Add 'Kubernetes' to Projects",
                target_section="Projects",
                keywords=["Kubernetes", "Docker"],
                job_description=SAMPLE_JD,
                company_name="Acme Corp",
            )
        self.assertEqual(resp["source"], "template")
        self.assertIn("Kubernetes", resp["suggestion"])


class TestTailoringChecklistPersistenceAndRematch(unittest.TestCase):
    """Tests DB persistence of checked items and score improvement on re-match."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "tailoring_test.db")
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE analyses (
                id TEXT PRIMARY KEY,
                resume_filename TEXT,
                company_name TEXT,
                job_description TEXT,
                results_json TEXT
            )
            """
        )
        _migration_022_resume_tailoring_checklist(cur)
        # Re-run migration to confirm idempotency
        _migration_022_resume_tailoring_checklist(cur)
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_ticked_items_persist_per_analysis_id(self) -> None:
        analysis_a = {
            "id": "analysis-aaa",
            "job_description": SAMPLE_JD,
            "resume_text": SAMPLE_RESUME_NEEDS_TAILORING,
            "results": {},
        }
        analysis_b = {
            "id": "analysis-bbb",
            "job_description": SAMPLE_JD,
            "resume_text": SAMPLE_RESUME_NEEDS_TAILORING,
            "results": {},
        }

        initial = build_tailoring_checklist_for_analysis(analysis_a, conn=self.conn)
        self.assertGreater(initial["total_items"], 0)
        self.assertEqual(initial["completed_count"], 0)

        target_item_id = initial["items"][0]["id"]
        set_checklist_item_status(
            "analysis-aaa",
            target_item_id,
            True,
            student_id="stu_42",
            conn=self.conn,
        )

        # Reloading checklist for analysis-aaa restores the persisted check
        reloaded_a = build_tailoring_checklist_for_analysis(analysis_a, conn=self.conn)
        self.assertEqual(reloaded_a["completed_count"], 1)
        self.assertTrue(reloaded_a["items"][0]["completed"])
        self.assertIn(target_item_id, get_completed_checklist_items("analysis-aaa", conn=self.conn))

        # Another analysis ID stays isolated
        reloaded_b = build_tailoring_checklist_for_analysis(analysis_b, conn=self.conn)
        self.assertEqual(reloaded_b["completed_count"], 0)

        # Unchecking persists as well
        set_checklist_item_status("analysis-aaa", target_item_id, False, student_id="stu_42", conn=self.conn)
        reloaded_after_uncheck = build_tailoring_checklist_for_analysis(analysis_a, conn=self.conn)
        self.assertEqual(reloaded_after_uncheck["completed_count"], 0)

    def test_rerun_shows_positive_match_score_change(self) -> None:
        before = generate_basic_fallback_analysis(
            SAMPLE_RESUME_NEEDS_TAILORING,
            SAMPLE_JD,
            company_name="Acme Corp",
        )
        after = generate_basic_fallback_analysis(
            SAMPLE_RESUME_WELL_TAILORED,
            SAMPLE_JD,
            company_name="Acme Corp",
        )
        prev_match = before["job_match"]["match_percentage"]
        new_match = after["job_match"]["match_percentage"]
        self.assertGreater(new_match, prev_match)


@unittest.skipUnless(HAS_TEMPLATE_DEPS, "jinja2 and bs4 are required for template rendering test")
class TestTailoringChecklistTemplate(unittest.TestCase):
    """Validates dashboard template snippet renders checklist controls and rematch panel."""

    def test_dashboard_snippet_renders_tailoring_card(self) -> None:
        template_path = PROJECT_ROOT / "templates" / "dashboard.html"
        raw_html = template_path.read_text(encoding="utf-8")
        marker_start = "{% if tailoring_checklist is defined and tailoring_checklist and tailoring_checklist.has_checklist %}"
        marker_end = "<!-- Skill Gap Analysis Table -->"
        start_idx = raw_html.index(marker_start)
        end_idx = raw_html.index(marker_end)
        snippet = raw_html[start_idx:end_idx]

        checklist = build_resume_tailoring_checklist(SAMPLE_RESUME_NEEDS_TAILORING, SAMPLE_JD)
        checklist["resume_text"] = SAMPLE_RESUME_NEEDS_TAILORING

        env = jinja2.Environment(autoescape=True)
        rendered = env.from_string(snippet).render(
            analysis_id="analysis-render-1",
            tailoring_checklist=checklist,
        )
        soup = BeautifulSoup(rendered, "html.parser")
        card = soup.find(id="tailoringChecklistCard")
        self.assertIsNotNone(card)
        checkboxes = card.find_all("input", class_="tailoring-checklist-checkbox")
        self.assertEqual(len(checkboxes), checklist["total_items"])
        self.assertIsNotNone(soup.find(id="tailoringResumeEditor"))
        self.assertIsNotNone(soup.find(id="btnTailoringRematch"))


@unittest.skipUnless(HAS_FLASK, "Flask is required for route integration tests")
class TestTailoringChecklistRoutes(unittest.TestCase):
    """Tests Flask API endpoints for checklist toggle persistence and rematch score delta."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "routes_test.db")

        import utils.database as db_mod
        from routes.analysis import analysis_bp

        self._orig_db_path = db_mod.DATABASE_PATH
        db_mod.DATABASE_PATH = self.db_path
        db_mod.init_database()

        self.app = flask.Flask(__name__)
        self.app.secret_key = "test-secret"
        self.app.register_blueprint(analysis_bp)
        self.client = self.app.test_client()

        initial_payload = generate_basic_fallback_analysis(
            SAMPLE_RESUME_NEEDS_TAILORING,
            SAMPLE_JD,
            company_name="Acme Corp",
        )
        db_mod.save_analysis(
            analysis_id="route-analysis-1",
            resume_filename="resume.pdf",
            company_name="Acme Corp",
            job_description=SAMPLE_JD,
            results_dict=initial_payload,
            student_id="default_student",
            resume_text=SAMPLE_RESUME_NEEDS_TAILORING,
        )

    def tearDown(self) -> None:
        import utils.database as db_mod
        db_mod.DATABASE_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def test_toggle_and_rematch_routes(self) -> None:
        get_resp = self.client.get("/api/analysis/route-analysis-1/tailoring-checklist")
        self.assertEqual(get_resp.status_code, 200)
        get_data = get_resp.get_json()
        self.assertTrue(get_data["success"])
        first_item_id = get_data["checklist"]["items"][0]["id"]

        toggle_resp = self.client.post(
            "/api/analysis/route-analysis-1/tailoring-checklist/toggle",
            json={"item_id": first_item_id, "completed": True},
        )
        self.assertEqual(toggle_resp.status_code, 200)
        self.assertEqual(toggle_resp.get_json()["completed_count"], 1)

        with patch("routes.analysis.coordinator_agent.analyze", side_effect=Exception("offline fallback")):
            rematch_resp = self.client.post(
                "/api/analysis/route-analysis-1/tailoring-checklist/rematch",
                json={"resume_text": SAMPLE_RESUME_WELL_TAILORED},
            )
        self.assertEqual(rematch_resp.status_code, 200)
        rematch_data = rematch_resp.get_json()
        self.assertTrue(rematch_data["success"])
        self.assertGreater(rematch_data["match_delta"], 0)
        self.assertGreater(rematch_data["new_match_percentage"], rematch_data["previous_match_percentage"])


if __name__ == "__main__":
    unittest.main()
