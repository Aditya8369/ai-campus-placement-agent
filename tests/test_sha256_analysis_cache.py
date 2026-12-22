import json
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _ensure_optional_stubs():
    if "dotenv" not in sys.modules:
        try:
            import dotenv  # noqa: F401
        except ImportError:
            mod = types.ModuleType("dotenv")
            mod.load_dotenv = lambda *args, **kwargs: False
            sys.modules["dotenv"] = mod

    if "flask" not in sys.modules:
        try:
            import flask  # noqa: F401
        except ImportError:
            flask_stub = types.ModuleType("flask")
            flask_stub.Flask = object
            flask_stub.g = types.SimpleNamespace()
            flask_stub.request = types.SimpleNamespace(headers={}, remote_addr="127.0.0.1", path="/")
            flask_stub.jsonify = lambda *a, **kw: (a, kw)
            flask_stub.flash = lambda *a, **kw: None
            flask_stub.redirect = lambda *a, **kw: None
            flask_stub.url_for = lambda endpoint, **kw: f"/{endpoint}"
            flask_stub.make_response = lambda *a, **kw: None
            flask_stub.render_template = lambda *a, **kw: ""
            flask_stub.session = {}
            flask_stub.current_app = types.SimpleNamespace(config={})
            flask_stub.Blueprint = lambda *a, **kw: object()
            flask_stub.has_request_context = lambda: False
            sys.modules["flask"] = flask_stub


try:
    import flask as _real_flask  # noqa: F401
    from app import app as flask_app

    _HAS_FLASK_APP = True
except (ImportError, SyntaxError):
    flask_app = None
    _HAS_FLASK_APP = False

_ensure_optional_stubs()

import config  # noqa: E402
from tests.factories import create_analysis, make_student  # noqa: E402
from utils.analysis_cache import (  # noqa: E402
    build_analysis_cache_key,
    compute_analysis_hash,
    get_cached_analysis,
    set_cached_analysis,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestSHA256AnalysisCache(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_sha256_cache.db"

        self._orig_db = config.DATABASE_PATH
        self._orig_cfg_db = config.Config.DATABASE_PATH
        self._orig_enabled = config.Config.ANALYSIS_CACHE_ENABLED
        self._orig_version = config.Config.PROMPT_VERSION

        config.DATABASE_PATH = str(self.db_path)
        config.Config.DATABASE_PATH = str(self.db_path)
        config.Config.ANALYSIS_CACHE_ENABLED = True
        config.Config.PROMPT_VERSION = "2026.12.1"

        conn = sqlite3.connect(str(self.db_path))
        conn.execute(
            """
            CREATE TABLE analyses (
                id TEXT PRIMARY KEY,
                resume_filename TEXT,
                company_name TEXT,
                target_role TEXT,
                resume_text TEXT,
                job_description TEXT,
                results_json TEXT,
                student_id TEXT DEFAULT 'default_student',
                version_number INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        config.DATABASE_PATH = self._orig_db
        config.Config.DATABASE_PATH = self._orig_cfg_db
        config.Config.ANALYSIS_CACHE_ENABLED = self._orig_enabled
        config.Config.PROMPT_VERSION = self._orig_version
        self._tmpdir.cleanup()

    def test_sha256_hash_changes_when_resume_or_jd_changes(self):
        h1 = compute_analysis_hash("Python developer resume", "Backend API JD", "ExampleCorp")
        h_same_ws = compute_analysis_hash("  Python   developer\nresume ", "Backend  API JD", "examplecorp")
        h_diff_resume = compute_analysis_hash("Java developer resume", "Backend API JD", "ExampleCorp")
        h_diff_jd = compute_analysis_hash("Python developer resume", "Frontend React JD", "ExampleCorp")

        self.assertEqual(len(h1), 64)
        self.assertRegex(h1, r"^[0-9a-f]{64}$")
        self.assertEqual(h1, h_same_ws)
        self.assertNotEqual(h1, h_diff_resume)
        self.assertNotEqual(h1, h_diff_jd)

    def test_cache_hit_miss_and_force_refresh_without_extra_api_calls(self):
        resume = "Aarav Sharma | Python, Flask, SQL, Docker"
        options = {"company_name": "ExampleCorp", "target_role": "Backend Intern", "job_description": "Flask & SQL"}

        api_calls = []

        def fake_analyze_or_run(user_id, text, selected_options, bypass_cache=False):
            if not bypass_cache:
                cached = get_cached_analysis(
                    user_id=user_id,
                    extracted_text=text,
                    selected_options=selected_options,
                    db_path=str(self.db_path),
                )
                if cached is not None:
                    return cached

            api_calls.append((user_id, text, dict(selected_options)))
            payload = {
                "resume_analysis": {"ats_score": 80 + len(api_calls)},
                "job_match": {"match_percentage": 75},
                "call_number": len(api_calls),
            }
            return set_cached_analysis(
                user_id=user_id,
                extracted_text=text,
                selected_options=selected_options,
                result_payload=payload,
                db_path=str(self.db_path),
            )

        # 1. Initial call -> cache miss (1 AI call)
        r1 = fake_analyze_or_run("student-1", resume, options)
        self.assertEqual(len(api_calls), 1)
        self.assertFalse(r1["_cache"]["hit"])

        # 2. Identical inputs -> cache hit (NO extra AI call)
        r2 = fake_analyze_or_run("student-1", resume, options)
        self.assertEqual(len(api_calls), 1)
        self.assertTrue(r2["_cache"]["hit"])
        self.assertEqual(r2["call_number"], 1)

        # 3. Changed resume -> cache miss (2nd AI call)
        r3 = fake_analyze_or_run("student-1", f"{resume}\nAdded Kubernetes project", options)
        self.assertEqual(len(api_calls), 2)
        self.assertFalse(r3["_cache"]["hit"])
        self.assertEqual(r3["call_number"], 2)

        # 4. Changed JD -> cache miss (3rd AI call)
        r4 = fake_analyze_or_run(
            "student-1",
            resume,
            {**options, "job_description": "Go & Distributed Systems"},
        )
        self.assertEqual(len(api_calls), 3)
        self.assertFalse(r4["_cache"]["hit"])

        # 5. Force refresh on identical inputs -> bypasses cache and updates entry (4th AI call)
        self.assertIsNone(
            get_cached_analysis(
                user_id="student-1",
                extracted_text=resume,
                selected_options=options,
                force_refresh=True,
                db_path=str(self.db_path),
            )
        )
        r5 = fake_analyze_or_run("student-1", resume, options, bypass_cache=True)
        self.assertEqual(len(api_calls), 4)
        self.assertFalse(r5["_cache"]["hit"])
        self.assertEqual(r5["call_number"], 4)

        # 6. Subsequent identical lookup sees updated value without extra AI call
        r6 = fake_analyze_or_run("student-1", resume, options)
        self.assertEqual(len(api_calls), 4)
        self.assertTrue(r6["_cache"]["hit"])
        self.assertEqual(r6["call_number"], 4)

    def test_route_hash_lookup_and_basic_fallback_exclusion(self):
        resume = "Resume content A"
        jd = "Job Description A"
        company = "ExampleCorp"
        input_hash = compute_analysis_hash(resume, jd, company)

        s1 = make_student(id="stu-1")["id"]
        s2 = make_student(id="stu-2")["id"]
        create_analysis(
            s1,
            db_path=str(self.db_path),
            analysis_id="ana-full-1",
            company_name=company,
            resume_text=resume,
            job_description=jd,
            ats_score=88,
        )
        create_analysis(
            s2,
            db_path=str(self.db_path),
            analysis_id="ana-basic-1",
            company_name=company,
            resume_text=resume,
            job_description=jd,
            results={"is_basic_analysis": True, "resume_analysis": {"ats_score": 50}},
        )

        set_cached_analysis(input_hash=input_hash, analysis_id="ana-full-1", student_id="stu-1", db_path=str(self.db_path))
        hit = get_cached_analysis(input_hash, student_id="stu-1", db_path=str(self.db_path))
        self.assertIsNotNone(hit)
        self.assertEqual(hit["id"], "ana-full-1")
        self.assertEqual(hit["results"]["resume_analysis"]["ats_score"], 88)

        # Different student or force_refresh=True misses
        self.assertIsNone(get_cached_analysis(input_hash, student_id="stu-other", db_path=str(self.db_path)))
        self.assertIsNone(get_cached_analysis(input_hash, student_id="stu-1", force_refresh=True, db_path=str(self.db_path)))

        # Basic fallback analyses must never be cached
        basic_hash = compute_analysis_hash("Fallback resume", jd, company)
        self.assertIsNone(
            set_cached_analysis(input_hash=basic_hash, analysis_id="ana-basic-1", student_id="stu-2", db_path=str(self.db_path))
        )
        self.assertIsNone(get_cached_analysis(basic_hash, student_id="stu-2", db_path=str(self.db_path)))

    def test_index_template_exposes_force_refresh_option(self):
        html = (PROJECT_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('name="force_refresh"', html)
        self.assertIn("forceRefreshCheckbox", html)

    @unittest.skipUnless(_HAS_FLASK_APP, "Flask dependencies not installed in local Python environment")
    def test_flask_analyze_endpoint_cache_hit_miss_and_force_refresh(self):
        flask_app.config["TESTING"] = True
        flask_app.config["WTF_CSRF_ENABLED"] = False

        payload = {
            "resume_analysis": {"ats_score": 86, "summary": "Cached test", "strengths": ["Python"]},
            "job_match": {"match_percentage": 80, "matched_skills": ["Python"], "missing_skills": []},
            "skill_gap": [],
            "learning_roadmap": [],
            "interview_questions": {"hr": ["Q1"], "technical": ["Q2"], "behavioral": ["Q3"]},
            "overall_recommendation_summary": "Good match.",
        }

        with patch("routes.analysis.coordinator_agent.analyze", return_value=payload) as mock_analyze:
            with flask_app.test_client() as client:
                with client.session_transaction() as sess:
                    sess["user_id"] = "cache-user-1"

                r1 = client.post(
                    "/analyze",
                    data={
                        "resume_text": "Flask developer resume with PostgreSQL and REST APIs " * 4,
                        "job_description": "Looking for Python Flask engineer",
                        "company_name": "ExampleCorp",
                        "privacy_consent": "true",
                    },
                    follow_redirects=False,
                )
                self.assertIn(r1.status_code, (200, 302))
                self.assertEqual(mock_analyze.call_count, 1)

                # Identical inputs -> cache hit, coordinator_agent.analyze NOT called again
                r2 = client.post(
                    "/analyze",
                    data={
                        "resume_text": "Flask developer resume with PostgreSQL and REST APIs " * 4,
                        "job_description": "Looking for Python Flask engineer",
                        "company_name": "ExampleCorp",
                        "privacy_consent": "true",
                    },
                    follow_redirects=False,
                )
                self.assertIn(r2.status_code, (200, 302))
                self.assertIn("from_cache=1", r2.headers.get("Location", ""))
                self.assertEqual(mock_analyze.call_count, 1)

                # Force refresh -> bypasses cache and triggers fresh AI call
                r3 = client.post(
                    "/analyze",
                    data={
                        "resume_text": "Flask developer resume with PostgreSQL and REST APIs " * 4,
                        "job_description": "Looking for Python Flask engineer",
                        "company_name": "ExampleCorp",
                        "privacy_consent": "true",
                        "force_refresh": "true",
                    },
                    follow_redirects=False,
                )
                self.assertIn(r3.status_code, (200, 302))
                self.assertEqual(mock_analyze.call_count, 2)


if __name__ == "__main__":
    unittest.main()
