"""
Tests for Issue #2389: Recruiter 6-Second Resume Skim Simulator.
"""

from __future__ import annotations

import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment

from utils.recruiter_six_second_skim import (
    SAMPLE_SKIM_RESUME,
    RecruiterSkimError,
    delete_saved_skim_snapshot,
    list_saved_skim_snapshots,
    save_skim_snapshot,
    simulate_six_second_skim,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)

BURIED_RESUME = """Priya Nair
999 Example Lane, Bengaluru, Karnataka 560001
priya.nair@example.edu | +91 9811122233
github.com/priyanair
linkedin.com/in/priyanair
portfolio.example.dev/priyanair
Software Engineering Undergraduate

SUMMARY
Passionate and hardworking computer science student seeking exciting opportunities to apply problem solving skills, leadership experience, teamwork spirit, communication strengths, and software engineering fundamentals in a collaborative agile environment where continuous learning, product ownership, technical mentorship, and software craftsmanship drive long-term organizational excellence and career growth.

CERTIFICATIONS & ACTIVITIES
- Organizer, Annual Campus Hackathon 2025
- Volunteer Mentor, First-Year Coding Bootcamp
- Member, Competitive Programming Society
- Completed online workshop on Technical Writing
- Completed campus seminar on Cloud Basics
- Attended workshop on Container Orchestration
- Attended seminar on Distributed Databases
- Participated in Design Thinking Sprint
- Completed workshop on Open Source Governance
- Volunteer Coordinator, Alumni Talk Series
- Member, Web Accessibility Club

EXPERIENCE
Backend Engineering Intern | FinGrid Systems (May 2026 - Jul 2026)
- Designed and implemented resilient asynchronous invoice reconciliation microservices using Python and FastAPI that successfully reduced manual finance team processing delays by 48% across quarterly audits.
- Migrated legacy SQL reporting queries into indexed materialized views and Redis caches while mentoring two sophomore interns through weekly code reviews and sprint retrospectives.

PROJECTS
PulseQueue Job Scheduler | Python, PostgreSQL, Redis, Docker
- Built priority job runner sustaining 9,500 jobs/min with 99.95% delivery reliability across worker restarts.

EDUCATION
B.Tech Computer Science and Engineering — IIIT Hyderabad (2023 - 2027) | CGPA: 9.1/10

SKILLS
Python, FastAPI, PostgreSQL, Redis, Docker, Kubernetes, AWS, SQL, Git, PyTest
"""


class TestRecruiterSixSecondSkim2389(unittest.TestCase):
    def test_simulation_is_deterministic_and_runs_without_ai(self):
        first = simulate_six_second_skim(SAMPLE_SKIM_RESUME, target_role="Backend Engineer")
        second = simulate_six_second_skim(SAMPLE_SKIM_RESUME, target_role="Backend Engineer")

        self.assertEqual(first, second)
        self.assertTrue(first["deterministic"])
        self.assertFalse(first["ai_used"])
        self.assertEqual(first["skim_window_seconds"], 6.0)

        # Emphasizes name, current role, education, top skills, latest projects
        card = first["emphasized_card"]
        self.assertEqual(card["name"], "Aarav Sharma")
        self.assertIn("Student", card["current_role"])
        self.assertTrue(card["education"])
        self.assertIn("Python", card["top_skills"])
        self.assertTrue(card["latest_projects"])

    def test_highlights_at_least_five_scan_zones_and_misses_buried_sections(self):
        res = simulate_six_second_skim(BURIED_RESUME)
        zones = res["scan_zones"]
        self.assertGreaterEqual(len(zones), 5)
        self.assertEqual(len(zones), 6)

        zone_ids = [z["id"] for z in zones]
        self.assertEqual(
            zone_ids,
            [
                "header_name_role",
                "education",
                "top_skills",
                "latest_experience",
                "latest_projects",
                "summary_and_tail",
            ],
        )

        zone_map = {z["id"]: z for z in zones}
        self.assertEqual(zone_map["education"]["status"], "missed")
        self.assertEqual(zone_map["top_skills"]["status"], "missed")
        self.assertIn(zone_map["latest_projects"]["status"], ("partial", "missed"))
        self.assertGreater(res["missed_word_count"], 0)
        self.assertGreater(res["first_six_seconds"]["missed_count"], 0)
        self.assertGreater(res["first_six_seconds"]["buried_metrics_count"], 0)

    def test_suggestions_reference_specific_resume_sections(self):
        res = simulate_six_second_skim(BURIED_RESUME)
        suggestions = res["suggestions"]
        self.assertTrue(suggestions)

        referenced_sections = {s["section"] for s in suggestions}
        self.assertTrue({"Header", "Summary", "Skills", "Education", "Projects"}.issubset(referenced_sections))

        for sug in suggestions:
            self.assertIn(sug["section"], sug["recommendation"] + " " + sug["title"])
            self.assertIn(sug["action_type"], {"move_up", "shorten", "emphasize"})

    def test_results_not_stored_unless_explicitly_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "skim_test.db")

            # Running simulations or listing snapshots must NOT create/populate DB
            simulate_six_second_skim(SAMPLE_SKIM_RESUME)
            simulate_six_second_skim(BURIED_RESUME)
            self.assertEqual(list_saved_skim_snapshots("student_1", db_path=db_path), [])
            self.assertFalse(Path(db_path).exists())

            # Explicit save persists only when invoked
            saved = save_skim_snapshot(
                user_id="student_1",
                resume_text=SAMPLE_SKIM_RESUME,
                label="Baseline pass",
                target_role="Backend Intern",
                db_path=db_path,
            )
            self.assertTrue(Path(db_path).exists())

            conn = sqlite3.connect(db_path)
            count = conn.execute("SELECT COUNT(*) FROM recruiter_skim_snapshots").fetchone()[0]
            conn.close()
            self.assertEqual(count, 1)

            listed = list_saved_skim_snapshots("student_1", db_path=db_path)
            self.assertEqual(len(listed), 1)
            self.assertEqual(listed[0]["id"], saved["id"])
            self.assertEqual(listed[0]["label"], "Baseline pass")

            # User isolation & delete
            self.assertEqual(list_saved_skim_snapshots("student_2", db_path=db_path), [])
            self.assertTrue(delete_saved_skim_snapshot(user_id="student_1", snapshot_id=saved["id"], db_path=db_path))
            self.assertEqual(list_saved_skim_snapshots("student_1", db_path=db_path), [])

    def test_rejects_empty_or_oversized_inputs(self):
        with self.assertRaises(RecruiterSkimError):
            simulate_six_second_skim("   ")
        with self.assertRaises(RecruiterSkimError):
            simulate_six_second_skim("Too short")
        with self.assertRaises(RecruiterSkimError):
            simulate_six_second_skim("A" * 20001)

    def test_template_syntax_and_blueprint_registration(self):
        tpl_path = REPO_ROOT / "templates" / "recruiter_skim.html"
        html = tpl_path.read_text(encoding="utf-8")
        Environment(autoescape=True).parse(html, name="templates/recruiter_skim.html")

        for expected in (
            "6-Second Recruiter Skim Simulator",
            "scanZonesGrid",
            "btnSaveSkimSnapshot",
            "Not stored automatically",
            "Move &amp; Shorten Suggestions",
        ):
            self.assertIn(expected, html)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("recruiter_skim_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_endpoints_do_not_persist_without_explicit_save(self):
        from app import create_app

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False
            db_path = str(Path(tmp) / "flask_skim.db")
            app.config["DATABASE_PATH"] = db_path

            import utils.recruiter_six_second_skim as skim_mod
            orig_cfg_db = skim_mod.Config.DATABASE_PATH
            skim_mod.Config.DATABASE_PATH = db_path
            try:
                client = app.test_client()
                with client.session_transaction() as sess:
                    sess["user_id"] = "flask_skim_user"

                page = client.get("/resume-skim")
                self.assertEqual(page.status_code, 200)
                self.assertIn(b"6-Second Recruiter Skim Simulator", page.data)

                sim_res = client.post(
                    "/api/resume-skim/simulate",
                    json={"resume_text": BURIED_RESUME, "target_role": "Backend Engineer"},
                )
                self.assertEqual(sim_res.status_code, 200)
                body = sim_res.get_json()
                self.assertTrue(body["success"])
                self.assertFalse(body["saved"])
                self.assertGreaterEqual(len(body["simulation"]["scan_zones"]), 5)

                # Confirm nothing written yet
                list_empty = client.get("/api/resume-skim/saved").get_json()
                self.assertEqual(list_empty["count"], 0)

                # Now explicitly save
                save_res = client.post(
                    "/api/resume-skim/save",
                    json={"resume_text": BURIED_RESUME, "label": "Before moving Skills"},
                )
                self.assertEqual(save_res.status_code, 201)
                snap_id = save_res.get_json()["snapshot"]["id"]

                list_after = client.get("/api/resume-skim/saved").get_json()
                self.assertEqual(list_after["count"], 1)

                del_res = client.delete(f"/api/resume-skim/saved/{snap_id}")
                self.assertEqual(del_res.status_code, 200)
                self.assertEqual(client.get("/api/resume-skim/saved").get_json()["count"], 0)

                bad_res = client.post("/api/resume-skim/simulate", json={"resume_text": ""})
                self.assertEqual(bad_res.status_code, 400)
            finally:
                skim_mod.Config.DATABASE_PATH = orig_cfg_db


if __name__ == "__main__":
    unittest.main()
