"""Tests for Download My Data export contents, streaming, redaction, and access control (#1811)."""

import importlib.util
import io
import json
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


def _ensure_optional_test_deps() -> None:
    """Install lightweight stubs only when optional runtime deps are absent locally."""
    if importlib.util.find_spec("dotenv") is None and "dotenv" not in sys.modules:
        dotenv_mod = types.ModuleType("dotenv")
        dotenv_mod.load_dotenv = lambda *args, **kwargs: None
        sys.modules["dotenv"] = dotenv_mod

    if importlib.util.find_spec("PyPDF2") is None and "PyPDF2" not in sys.modules:
        pypdf2_mod = types.ModuleType("PyPDF2")
        errors_mod = types.ModuleType("PyPDF2.errors")

        class PdfReadError(Exception):
            pass

        errors_mod.PdfReadError = PdfReadError
        errors_mod.FileNotDecryptedError = PdfReadError
        errors_mod.DependencyError = PdfReadError
        pypdf2_mod.PdfReader = object
        pypdf2_mod.errors = errors_mod
        sys.modules["PyPDF2"] = pypdf2_mod
        sys.modules["PyPDF2.errors"] = errors_mod

    if (
        importlib.util.find_spec("google") is None
        or importlib.util.find_spec("google.genai") is None
    ) and "google.genai" not in sys.modules:
        google_mod = sys.modules.get("google") or types.ModuleType("google")
        genai_mod = types.ModuleType("google.genai")
        genai_types_mod = types.ModuleType("google.genai.types")
        genai_mod.Client = object
        genai_mod.types = genai_types_mod
        google_mod.genai = genai_mod
        sys.modules["google"] = google_mod
        sys.modules["google.genai"] = genai_mod
        sys.modules["google.genai.types"] = genai_types_mod

    if importlib.util.find_spec("flask") is None and "flask" not in sys.modules:
        class _StubFlaskModule(types.ModuleType):
            def __getattr__(self, _name):
                return lambda *args, **kwargs: None

        flask_mod = _StubFlaskModule("flask")

        class _StubBlueprint:
            def __init__(self, *args, **kwargs):
                pass

            def route(self, *_args, **_kwargs):
                return lambda fn: fn

        class _StubResponse:
            def __init__(self, body, mimetype="text/plain", headers=None, status=200):
                self.body = body
                self.mimetype = mimetype
                self.headers = headers or {}
                self.status_code = status

        flask_mod.Blueprint = _StubBlueprint
        flask_mod.Flask = type("Flask", (), {})
        flask_mod.Response = _StubResponse
        flask_mod.request = types.SimpleNamespace(args={}, path="/profile/download-data")
        flask_mod.session = {}
        flask_mod.current_app = types.SimpleNamespace(config={"TESTING": True})
        flask_mod.flash = lambda *args, **kwargs: None
        flask_mod.redirect = lambda *args, **kwargs: None
        flask_mod.url_for = lambda *args, **kwargs: ""
        flask_mod.render_template = lambda *args, **kwargs: ""
        flask_mod.make_response = lambda *args, **kwargs: None
        flask_mod.send_file = lambda buf, **kwargs: ("ZIP_FILE", buf, kwargs)
        flask_mod.stream_with_context = lambda gen: gen
        flask_mod.jsonify = lambda payload: payload
        flask_mod.g = types.SimpleNamespace()
        sys.modules["flask"] = flask_mod

        if "routes" not in sys.modules:
            routes_pkg = types.ModuleType("routes")
            routes_pkg.__path__ = [str(PROJECT_ROOT / "routes")]
            sys.modules["routes"] = routes_pkg

        if "agents" not in sys.modules:
            agents_pkg = types.ModuleType("agents")
            sys.modules["agents"] = agents_pkg
            for mod_name, attrs in (
                ("agents.coordinator", {"CoordinatorAgent": type("CoordinatorAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.interview_agent", {"InterviewAgent": type("InterviewAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.coding_agent", {"CodingAssessmentAgent": type("CodingAssessmentAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.star_agent", {"StarEvaluationAgent": type("StarEvaluationAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.github_agent", {"GitHubAnalyzerAgent": type("GitHubAnalyzerAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.internship_agent", {"InternshipRecommendationAgent": type("InternshipRecommendationAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.linkedin_agent", {"LinkedInAgent": type("LinkedInAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.coding_practice_agent", {"CodingPracticeAgent": type("CodingPracticeAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.outreach_agent", {"OutreachGeneratorAgent": type("OutreachGeneratorAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.self_introduction_agent", {
                    "SelfIntroductionAgent": type("SelfIntroductionAgent", (), {"__init__": lambda self, *a, **k: None}),
                    "calculate_speaking_time": lambda *a, **k: 0,
                }),
                ("agents.project_deep_dive_agent", {"ProjectDeepDiveAgent": type("ProjectDeepDiveAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.job_recommendation_agent", {"JobRecommendationAgent": type("JobRecommendationAgent", (), {"__init__": lambda self, *a, **k: None})}),
                ("agents.role_prep_agent", {"role_prep_agent": object(), "SUPPORTED_ROLES": []}),
            ):
                sub = types.ModuleType(mod_name)
                for attr_name, attr_val in attrs.items():
                    setattr(sub, attr_name, attr_val)
                sys.modules[mod_name] = sub

    if importlib.util.find_spec("werkzeug") is None and "werkzeug.utils" not in sys.modules:
        werkzeug_mod = types.ModuleType("werkzeug")
        werkzeug_utils = types.ModuleType("werkzeug.utils")
        werkzeug_sec = types.ModuleType("werkzeug.security")
        werkzeug_exc = types.ModuleType("werkzeug.exceptions")
        werkzeug_utils.secure_filename = lambda name: os.path.basename(str(name)).replace(" ", "_")
        werkzeug_sec.generate_password_hash = lambda pw: f"hashed:{pw}"
        werkzeug_sec.check_password_hash = lambda h, pw: h == f"hashed:{pw}"
        werkzeug_exc.RequestEntityTooLarge = type("RequestEntityTooLarge", (Exception,), {})
        werkzeug_exc.HTTPException = type("HTTPException", (Exception,), {})
        werkzeug_mod.utils = werkzeug_utils
        werkzeug_mod.security = werkzeug_sec
        werkzeug_mod.exceptions = werkzeug_exc
        sys.modules["werkzeug"] = werkzeug_mod
        sys.modules["werkzeug.utils"] = werkzeug_utils
        sys.modules["werkzeug.security"] = werkzeug_sec
        sys.modules["werkzeug.exceptions"] = werkzeug_exc


HAS_REAL_FLASK = importlib.util.find_spec("flask") is not None
_ensure_optional_test_deps()

import config
import routes.auth as auth_routes
from utils.database import (
    create_preparation_note,
    create_user,
    get_db_connection,
    init_db,
    save_analysis,
    save_calendar_event,
    save_coding_bookmark,
    save_job_application,
)
from utils.student_data_exporter import (
    build_student_data_export_manifest,
    stream_student_data_json_chunks,
)


class StudentDataExportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "test_export_1811.db")
        self._patches = [
            patch.object(config, "DATABASE_PATH", self.db_path),
            patch.object(config, "BASE_DIR", self._tmpdir.name),
        ]
        for p in self._patches:
            p.start()
        init_db()
        self._seed_users_and_records()

    def tearDown(self) -> None:
        for p in reversed(self._patches):
            p.stop()
        self._tmpdir.cleanup()

    def _seed_users_and_records(self) -> None:
        create_user(
            user_id="alice_1811",
            name="Alice Student",
            email="alice@campus.edu",
            password_hash="argon2$alice_super_secret_hash",
        )
        create_user(
            user_id="bob_1811",
            name="Bob Student",
            email="bob@campus.edu",
            password_hash="argon2$bob_super_secret_hash",
        )

        save_job_application(
            app_id="app_alice_1",
            student_id="alice_1811",
            company_name="Google",
            role_title="Software Engineer",
            status="Interviewing",
            application_date="2026-12-01",
            notes="Phone screen completed",
        )
        save_job_application(
            app_id="app_bob_1",
            student_id="bob_1811",
            company_name="SecretOtherCorp",
            role_title="Security Engineer",
            status="Offer",
            application_date="2026-12-02",
            notes="Bob confidential offer details",
        )

        save_analysis(
            analysis_id="ana_alice_1",
            resume_filename="alice_resume.pdf",
            company_name="Google",
            job_description="Backend SWE role",
            results_dict={
                "ats_score": 89,
                "strengths": ["Python", "SQL"],
                "api_key": "SHOULD_NOT_APPEAR_API_KEY",
                "auth_session_id": "SHOULD_NOT_APPEAR_SESSION",
            },
            student_id="alice_1811",
        )
        save_analysis(
            analysis_id="ana_bob_1",
            resume_filename="bob_resume.pdf",
            company_name="SecretOtherCorp",
            job_description="Bob private JD",
            results_dict={"ats_score": 71},
            student_id="bob_1811",
        )

        create_preparation_note(
            student_id="alice_1811",
            title="Graph Algorithms",
            description="Review Dijkstra and BFS.",
            category="DSA",
        )
        save_coding_bookmark(
            student_id="alice_1811",
            problem_id="two-sum",
            problem_data={"title": "Two Sum", "difficulty": "Easy"},
        )
        save_calendar_event(
            event_id="cal_alice_1",
            student_id="alice_1811",
            title="Mock Interview",
            event_type="interview",
            event_date="2026-12-20",
        )

        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE users
                SET verification_token = 'secret_verify_tok_alice',
                    two_factor_secret = 'JBSWY3DPEHPK3PXP',
                    two_factor_backup_codes = '["CODE1","CODE2"]'
                WHERE id = 'alice_1811'
                """
            )
            cursor.execute(
                """
                INSERT OR REPLACE INTO student_profiles (student_id, full_name, email, department, grad_year, target_role)
                VALUES ('alice_1811', 'Alice Student', 'alice@campus.edu', 'CSE', 2026, 'Backend Engineer')
                """
            )
            cursor.execute(
                """
                INSERT INTO interviews (id, analysis_id, current_question_index, questions_json, answers_json, completed)
                VALUES ('int_alice_1', 'ana_alice_1', 1, '["Tell me about Python GC"]', '[{"score": 8, "answer": "Refcounting + cyclic GC"}]', 1)
                """
            )
            cursor.execute(
                """
                INSERT INTO interviews (id, analysis_id, current_question_index, questions_json, answers_json, completed)
                VALUES ('int_bob_1', 'ana_bob_1', 1, '["Bob private question"]', '[{"score": 9, "answer": "Bob private answer"}]', 1)
                """
            )
            cursor.execute(
                """
                INSERT INTO aptitude_attempts (id, student_id, test_category, total_questions, correct_count, score_percentage, time_taken_seconds, time_limit_seconds, timed_out, topic_accuracy_json, weak_topics_json, results_json)
                VALUES ('apt_alice_1', 'alice_1811', 'Quant', 10, 9, 90.0, 120, 300, 0, '{"Probability": 100}', '[]', '{"grade": "A"}')
                """
            )
            conn.commit()

    def test_export_contains_user_profile_applications_interviews_and_saved_results_without_leaks_or_secrets(self) -> None:
        manifest = build_student_data_export_manifest("alice_1811")
        raw = json.dumps(manifest)

        # Profile, applications, interview history, and saved results present
        self.assertEqual(manifest["metadata"]["student_id"], "alice_1811")
        self.assertEqual(manifest["profile"]["account"]["name"], "Alice Student")
        self.assertEqual(manifest["profile"]["placement_profile"]["department"], "CSE")
        self.assertEqual([a["company_name"] for a in manifest["job_applications"]], ["Google"])
        self.assertEqual([i["id"] for i in manifest["mock_interviews"]], ["int_alice_1"])
        self.assertEqual([a["id"] for a in manifest["placement_analyses"]], ["ana_alice_1"])
        self.assertEqual([a["id"] for a in manifest["aptitude_attempts"]], ["apt_alice_1"])

        # Strict isolation: Bob's records never appear
        self.assertNotIn("bob_1811", raw)
        self.assertNotIn("SecretOtherCorp", raw)
        self.assertNotIn("Bob private", raw)
        self.assertNotIn("int_bob_1", raw)

        # Strict secret exclusion
        for secret_str in (
            "alice_super_secret_hash",
            "password_hash",
            "secret_verify_tok_alice",
            "JBSWY3DPEHPK3PXP",
            "CODE1",
            "SHOULD_NOT_APPEAR_API_KEY",
            "SHOULD_NOT_APPEAR_SESSION",
        ):
            self.assertNotIn(secret_str, raw)

    def test_large_export_streams_incrementally_as_valid_json(self) -> None:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            for idx in range(120):
                cursor.execute(
                    """
                    INSERT INTO job_applications (id, student_id, company_name, role_title, status, application_date, notes)
                    VALUES (?, 'alice_1811', ?, 'SWE', 'Applied', '2026-12-05', ?)
                    """,
                    (f"app_bulk_{idx}", f"StreamCorp_{idx}", f"Detailed interview prep log entry #{idx} " * 15),
                )
            conn.commit()

        gen = stream_student_data_json_chunks("alice_1811", batch_size=15, chunk_target_chars=2048)
        first_chunk = next(gen)
        self.assertTrue(first_chunk.startswith("{"))
        self.assertIn("alice_1811", first_chunk)

        rest_chunks = list(gen)
        self.assertGreater(len(rest_chunks), 3, "Large export should yield multiple streamed chunks")

        parsed = json.loads(first_chunk + "".join(rest_chunks))
        self.assertEqual(parsed["summary_counts"]["job_applications_count"], 121)
        self.assertEqual(parsed["summary_counts"]["analyses_count"], 1)
        self.assertEqual(parsed["summary_counts"]["interviews_count"], 1)

    def test_export_route_enforces_signed_in_session_and_ignores_student_id_param(self) -> None:
        # 1. Direct route handler access control (works in both stubbed and real Flask environments)
        unauth_session = {}
        tampered_request = types.SimpleNamespace(
            args={"student_id": "bob_1811", "format": "json"},
            path="/profile/download-data",
        )
        with patch.object(auth_routes, "flask_session", unauth_session), patch.object(
            auth_routes, "request", tampered_request
        ):
            self.assertIsNone(auth_routes._resolve_authenticated_export_user_id())
            if not HAS_REAL_FLASK:
                res_dl, code_dl = auth_routes.api_student_data_export_download()
                self.assertEqual(code_dl, 401)
                self.assertEqual(res_dl["status"], "error")

                res_manifest, code_manifest = auth_routes.api_account_export_manifest()
                self.assertEqual(code_manifest, 401)

                res_st_manifest, code_st = auth_routes.api_student_data_export_manifest()
                self.assertEqual(code_st, 401)

        # 2. Signed-in Alice requesting /profile/download-data with tampered ?student_id=bob_1811
        # gets ONLY Alice's streamed JSON attachment
        alice_session = {"user_id": "alice_1811"}
        default_profile_req = types.SimpleNamespace(
            args={"student_id": "bob_1811"},
            path="/profile/download-data",
        )
        with patch.object(auth_routes, "flask_session", alice_session), patch.object(
            auth_routes, "request", default_profile_req
        ):
            self.assertEqual(auth_routes._resolve_authenticated_export_user_id(), "alice_1811")
            if not HAS_REAL_FLASK:
                resp = auth_routes.api_student_data_export_download()
                self.assertEqual(resp.mimetype, "application/json")
                disp = resp.headers.get("Content-Disposition", "")
                self.assertIn("attachment", disp)
                self.assertIn(".json", disp)
                self.assertIn("alice_1811", disp)
                parsed = json.loads("".join(resp.body))
                self.assertEqual(parsed["metadata"]["student_id"], "alice_1811")
                self.assertNotIn("SecretOtherCorp", json.dumps(parsed))

    @unittest.skipUnless(HAS_REAL_FLASK, "Full Flask client access-control test runs when Flask is installed")
    def test_flask_client_blocks_unauthenticated_and_isolates_signed_in_user(self) -> None:
        from app import app

        app.config["TESTING"] = True
        app.config["ENFORCE_LOGIN_IN_TESTS"] = True
        try:
            with app.test_client() as client:
                unauth_dl = client.get("/profile/download-data?student_id=bob_1811")
                self.assertIn(unauth_dl.status_code, (302, 401))

                with client.session_transaction() as sess:
                    sess["user_id"] = "alice_1811"

                auth_dl = client.get("/profile/download-data?student_id=bob_1811")
                self.assertEqual(auth_dl.status_code, 200)
                self.assertEqual(auth_dl.mimetype, "application/json")
                payload = json.loads(auth_dl.data.decode("utf-8"))
                self.assertEqual(payload["metadata"]["student_id"], "alice_1811")
                self.assertNotIn("SecretOtherCorp", auth_dl.data.decode("utf-8"))
        finally:
            app.config["ENFORCE_LOGIN_IN_TESTS"] = False


if __name__ == "__main__":
    unittest.main()
