"""Tests for Issue #2233: Course Progress Tracker linked to Skills, Roadmap & Export."""

import importlib.util
import io
import json
import sqlite3
import sys
import tempfile
import types
import unittest
import zipfile
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

try:
    import dotenv  # noqa: F401
except ImportError:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None

if not _HAS_FLASK:
    _flask_stub = types.ModuleType("flask")
    _flask_stub.Blueprint = lambda *a, **kw: None
    _flask_stub.g = types.SimpleNamespace()
    _flask_stub.request = None
    _flask_stub.jsonify = lambda *a, **kw: None
    _flask_stub.flash = lambda *a, **kw: None
    _flask_stub.redirect = lambda *a, **kw: None
    _flask_stub.url_for = lambda *a, **kw: ""
    _flask_stub.make_response = lambda *a, **kw: None
    _flask_stub.render_template = lambda *a, **kw: ""
    _flask_stub.session = {}
    sys.modules["flask"] = _flask_stub

from utils.course_tracker_service import (
    CourseTrackerValidationError,
    apply_course_progress_to_roadmap,
    create_student_course,
    delete_student_course,
    generate_course_resume_line,
    get_course_tracker_summary,
    get_student_course,
    list_student_courses,
    summarize_linked_skill_progress,
    update_student_course,
)
from utils.export_schema_validator import SCHEMAS_DIR, validate_export_against_schema
from utils.student_data_exporter import (
    build_student_data_export_manifest,
    generate_student_data_zip_package,
    stream_student_data_json_chunks,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_temp_conn_ctx(db_file: Path):
    @contextmanager
    def _temp_conn():
        conn = sqlite3.connect(str(db_file))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    return _temp_conn


class TestCourseProgressTracker2233(unittest.TestCase):
    def test_course_crud_validation_and_ownership_isolation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "courses_crud.db"
            conn_ctx = _make_temp_conn_ctx(db_file)

            with patch("utils.course_tracker_service.get_db_connection", side_effect=conn_ctx):
                # 1. Create not_started course
                c1 = create_student_course(
                    student_id="stu_a",
                    course_title="Docker & Kubernetes Mastery",
                    platform="Udemy",
                    course_url="https://www.udemy.com/course/docker-kubernetes/",
                    target_skill="Docker",
                    progress_pct=0,
                    notes="Start after finishing resume edits",
                )
                self.assertEqual(c1["status"], "not_started")
                self.assertEqual(c1["progress_pct"], 0)
                self.assertIsNone(c1["suggested_resume_line"])
                self.assertFalse(c1["is_completed"])

                # 2. Update progress -> in_progress
                c1_mid = update_student_course(
                    "stu_a",
                    c1["id"],
                    {"progress_pct": 55, "notes": "Completed Compose section"},
                )
                self.assertEqual(c1_mid["status"], "in_progress")
                self.assertEqual(c1_mid["progress_pct"], 55)
                self.assertIsNone(c1_mid["suggested_resume_line"])

                # 3. Complete course -> completed + suggested resume line
                c1_done = update_student_course("stu_a", c1["id"], {"progress_pct": 100})
                self.assertEqual(c1_done["status"], "completed")
                self.assertTrue(c1_done["is_completed"])
                self.assertIsNotNone(c1_done["completed_at"])
                self.assertIn("Docker & Kubernetes Mastery", c1_done["suggested_resume_line"])
                self.assertIn("Udemy", c1_done["suggested_resume_line"])
                self.assertIn("Docker", c1_done["suggested_resume_line"])

                # 4. Ownership isolation for stu_b
                self.assertIsNone(get_student_course("stu_b", c1["id"]))
                self.assertIsNone(update_student_course("stu_b", c1["id"], {"progress_pct": 10}))
                self.assertFalse(delete_student_course("stu_b", c1["id"]))
                self.assertEqual(len(list_student_courses("stu_a")), 1)
                self.assertEqual(len(list_student_courses("stu_b")), 0)

                # 5. Reverting progress below 100 clears completion state
                c1_reverted = update_student_course("stu_a", c1["id"], {"progress_pct": 80})
                self.assertEqual(c1_reverted["status"], "in_progress")
                self.assertIsNone(c1_reverted["suggested_resume_line"])
                self.assertEqual(c1_reverted["resume_line"], "")

                # 6. Validation errors
                with self.assertRaises(CourseTrackerValidationError):
                    create_student_course("stu_a", "")
                with self.assertRaises(CourseTrackerValidationError):
                    create_student_course("stu_a", "Valid", course_url="javascript:alert(1)")
                with self.assertRaises(CourseTrackerValidationError):
                    create_student_course("stu_a", "Valid", progress_pct=120)
                with self.assertRaises(CourseTrackerValidationError):
                    create_student_course("stu_a", "Valid", progress_pct=-5)
                with self.assertRaises(CourseTrackerValidationError):
                    create_student_course("stu_a", "Valid", progress_pct=True)

                # 7. Delete owned course
                self.assertTrue(delete_student_course("stu_a", c1["id"]))
                self.assertEqual(list_student_courses("stu_a"), [])

    def test_roadmap_skill_linkage_and_false_merge_guard(self):
        courses = [
            {
                "id": "crs_1",
                "student_id": "stu_1",
                "course_title": "Java Core Concurrency",
                "platform": "Coursera",
                "course_url": "https://coursera.org/java-concurrency",
                "target_skill": "Java",
                "progress_pct": 100,
                "status": "completed",
                "is_completed": True,
                "resume_line": generate_course_resume_line("Java Core Concurrency", "Coursera", "Java"),
                "suggested_resume_line": generate_course_resume_line("Java Core Concurrency", "Coursera", "Java"),
                "notes": "",
                "completed_at": "2026-12-19T10:00:00Z",
            },
            {
                "id": "crs_2",
                "student_id": "stu_1",
                "course_title": "SQL Performance Indexing",
                "platform": "edX",
                "course_url": "",
                "target_skill": "SQL",
                "progress_pct": 40,
                "status": "in_progress",
                "is_completed": False,
                "resume_line": "",
                "suggested_resume_line": None,
                "notes": "",
                "completed_at": None,
            },
        ]

        skill_map = summarize_linked_skill_progress(courses=courses)
        self.assertEqual(skill_map["java"]["status"], "completed")
        self.assertEqual(skill_map["sql"]["status"], "in_progress")
        self.assertEqual(skill_map["sql"]["max_progress_pct"], 40)

        plan = [
            {"week": "Week 1", "skills": ["Java", "JavaScript", "SQL"]},
            {"week": "Week 2", "skills": ["System Design"]},
        ]
        enriched = apply_course_progress_to_roadmap(plan, courses=courses)
        self.assertEqual(enriched["stats"]["completed"], 1)
        self.assertEqual(enriched["stats"]["linked_skills_completed"], 1)

        wk1_statuses = {s["skill"]: s for s in enriched["plan"][0]["skill_statuses"]}
        self.assertEqual(wk1_statuses["Java"]["status"], "completed")
        self.assertEqual(wk1_statuses["SQL"]["status"], "in_progress")
        self.assertEqual(wk1_statuses["SQL"]["max_progress_pct"], 40)
        # Guard against Java matching JavaScript
        self.assertEqual(wk1_statuses["JavaScript"]["status"], "unlinked")
        self.assertEqual(len(enriched["plan"][0]["completed_courses"]), 1)

        wk2_statuses = {s["skill"]: s for s in enriched["plan"][1]["skill_statuses"]}
        self.assertEqual(wk2_statuses["System Design"]["status"], "unlinked")

    def test_tracked_courses_included_in_personal_data_export_and_schema(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "export_courses.db"
            conn_ctx = _make_temp_conn_ctx(db_file)

            with (
                patch("utils.course_tracker_service.get_db_connection", side_effect=conn_ctx),
                patch("utils.student_data_exporter.get_db_connection", side_effect=conn_ctx),
            ):
                created = create_student_course(
                    student_id="stu_export_1",
                    course_title="Applied Machine Learning",
                    platform="DeepLearning.AI",
                    course_url="https://www.coursera.org/specializations/machine-learning",
                    target_skill="Machine Learning",
                    progress_pct=100,
                )
                create_student_course(
                    student_id="stu_other",
                    course_title="Private Course",
                    platform="Udemy",
                    target_skill="Go",
                    progress_pct=25,
                )

                manifest = build_student_data_export_manifest("stu_export_1")
                streamed = json.loads("".join(stream_student_data_json_chunks("stu_export_1")))
                zip_bytes = generate_student_data_zip_package("stu_export_1")

            schema_path = SCHEMAS_DIR / "student_data_export.schema.json"
            self.assertEqual(validate_export_against_schema(manifest, schema_path), [])
            self.assertEqual(validate_export_against_schema(streamed, schema_path), [])

            self.assertEqual(manifest["summary_counts"]["tracked_courses_count"], 1)
            self.assertEqual(streamed["summary_counts"]["tracked_courses_count"], 1)
            self.assertEqual(len(manifest["tracked_courses"]), 1)
            self.assertEqual(manifest["tracked_courses"][0]["id"], created["id"])
            self.assertIn("Applied Machine Learning", manifest["tracked_courses"][0]["resume_line"])

            with zipfile.ZipFile(io.BytesIO(zip_bytes.getvalue()), "r") as zf:
                names = set(zf.namelist())
                self.assertIn("tracked_courses.json", names)
                zip_courses = json.loads(zf.read("tracked_courses.json").decode("utf-8"))
                self.assertEqual(len(zip_courses), 1)
                self.assertEqual(zip_courses[0]["course_title"], "Applied Machine Learning")
                readme = zf.read("README.md").decode("utf-8")
                self.assertIn("Tracked Courses:", readme)

    def test_template_and_route_wiring_present(self):
        dashboard_html = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("roadmapCourseTrackerCard", dashboard_html)
        self.assertIn("roadmap-skill-badge", dashboard_html)
        self.assertIn("js/course_tracker.js", dashboard_html)

        course_html = (REPO_ROOT / "templates" / "course_tracker.html").read_text(encoding="utf-8")
        self.assertIn("Course Progress Tracker – AI Campus Placement Agent", course_html)

        base_html = (REPO_ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertIn('href="/courses"', base_html)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("course_tracker_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask is required for route integration tests")
    def test_course_tracker_flask_endpoints(self):
        from app import create_app

        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "flask_courses.db"
            conn_ctx = _make_temp_conn_ctx(db_file)
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False

            with patch("utils.course_tracker_service.get_db_connection", side_effect=conn_ctx):
                client = app.test_client()
                self.assertEqual(client.get("/api/courses").status_code, 401)
                self.assertEqual(client.get("/courses").status_code, 200)

                with client.session_transaction() as sess:
                    sess["user_id"] = "flask_stu_2233"

                create_res = client.post(
                    "/api/courses",
                    json={
                        "course_title": "System Design Fundamentals",
                        "platform": "Coursera",
                        "course_url": "https://coursera.org/learn/system-design",
                        "target_skill": "System Design",
                        "progress_pct": 100,
                    },
                )
                self.assertEqual(create_res.status_code, 201)
                cdata = create_res.get_json()
                self.assertTrue(cdata["success"])
                self.assertIn("System Design Fundamentals", cdata["suggested_resume_line"])
                cid = cdata["course"]["id"]

                list_res = client.get("/api/courses")
                self.assertEqual(list_res.status_code, 200)
                ldata = list_res.get_json()
                self.assertEqual(ldata["stats"]["completed"], 1)
                self.assertEqual(ldata["skill_progress_map"]["system design"]["status"], "completed")

                patch_res = client.patch(f"/api/courses/{cid}", json={"progress_pct": 60})
                self.assertEqual(patch_res.status_code, 200)
                self.assertEqual(patch_res.get_json()["course"]["status"], "in_progress")

                del_res = client.delete(f"/api/courses/{cid}")
                self.assertEqual(del_res.status_code, 200)


if __name__ == "__main__":
    unittest.main()
