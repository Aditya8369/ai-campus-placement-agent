"""
Tests for Issue #2385: 1 / 3 / 5-Year Career Goals & Answer Outline Builder.
"""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment

from utils.career_goals_service import (
    HORIZON_PROMPTS,
    CareerGoalsError,
    delete_career_goal,
    generate_five_year_answer_outline,
    list_career_goals,
    save_career_goal,
    update_career_goal,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)


class TestCareerGoals2385(unittest.TestCase):
    def test_prompts_cover_1_3_and_5_years_with_role_skills_learning(self):
        self.assertEqual(set(HORIZON_PROMPTS.keys()), {1, 3, 5})
        for h in (1, 3, 5):
            self.assertTrue(HORIZON_PROMPTS[h]["role_prompt"])
            self.assertTrue(HORIZON_PROMPTS[h]["skills_prompt"])
            self.assertTrue(HORIZON_PROMPTS[h]["learning_prompt"])

    def test_goals_can_be_saved_edited_deleted_and_suggest_roadmap_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "career_goals.db")

            # Save 1, 3, 5 year goals (private by default)
            g1 = save_career_goal(
                student_id="alice_1",
                payload={
                    "horizon_years": 1,
                    "target_role": "Backend Software Engineer",
                    "skills": "Python, SQL, REST APIs",
                    "learning_focus": "Shipping tested backend APIs and production debugging",
                },
                db_path=db_path,
            )
            g5 = save_career_goal(
                student_id="alice_1",
                payload={
                    "horizon_years": 5,
                    "target_role": "Staff Backend Engineer",
                    "skills": ["Architecture", "Technical Mentorship"],
                    "learning_focus": "Designing reliable high-throughput systems",
                },
                db_path=db_path,
            )
            g3 = save_career_goal(
                student_id="alice_1",
                payload={
                    "horizon_years": 3,
                    "target_role": "Senior Service Owner",
                    "skills": "Distributed Systems, Docker, AWS",
                    "learning_focus": "Leading cross-team design docs and cloud reliability",
                },
                db_path=db_path,
            )

            # Each goal is private by default and suggests at least one roadmap task
            for g in (g1, g3, g5):
                self.assertTrue(g["is_private"])
                self.assertGreaterEqual(len(g["roadmap_tasks"]), 1)
                for task in g["roadmap_tasks"]:
                    self.assertTrue(task["title"])
                    self.assertTrue(task["url"])

            # Fallback task guarantee even on niche skill keywords
            niche = save_career_goal(
                student_id="alice_1",
                payload={
                    "horizon_years": 1,
                    "target_role": "Embedded Firmware Developer",
                    "skills": "Verilog",
                    "learning_focus": "Board bring-up protocols",
                },
                db_path=db_path,
            )
            self.assertGreaterEqual(len(niche["roadmap_tasks"]), 1)

            # Listed ordered 1 -> 3 -> 5
            listed = list_career_goals("alice_1", db_path=db_path)
            self.assertEqual(len(listed), 4)
            self.assertEqual([x["horizon_years"] for x in listed], [1, 1, 3, 5])

            # Edit goal refreshes role, skills, and roadmap tasks
            edited = update_career_goal(
                student_id="alice_1",
                goal_id=g1["id"],
                payload={
                    "target_role": "Data Platform Engineer",
                    "skills": "SQL, Python, Docker",
                    "learning_focus": "Optimizing Postgres query latency",
                },
                db_path=db_path,
            )
            self.assertEqual(edited["target_role"], "Data Platform Engineer")
            self.assertGreaterEqual(len(edited["roadmap_tasks"]), 1)

            # Delete goal removes it
            self.assertTrue(delete_career_goal(student_id="alice_1", goal_id=niche["id"], db_path=db_path))
            self.assertEqual(len(list_career_goals("alice_1", db_path=db_path)), 3)

    def test_answer_outline_generated_from_saved_goals(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "outline.db")

            empty_outline = generate_five_year_answer_outline([])
            self.assertFalse(empty_outline["has_goals"])

            save_career_goal(
                student_id="bob_2",
                payload={
                    "horizon_years": 1,
                    "target_role": "Full-Stack Developer",
                    "skills": "React, Python, SQL",
                    "learning_focus": "end-to-end feature ownership",
                },
                db_path=db_path,
            )
            save_career_goal(
                student_id="bob_2",
                payload={
                    "horizon_years": 3,
                    "target_role": "Tech Lead in Training",
                    "skills": "System Design, Docker",
                    "learning_focus": "mentoring junior engineers",
                },
                db_path=db_path,
            )
            g5 = save_career_goal(
                student_id="bob_2",
                payload={
                    "horizon_years": 5,
                    "target_role": "Principal Product Architect",
                    "skills": "Distributed Systems, Product Strategy",
                    "learning_focus": "scaling core multi-region architecture",
                },
                db_path=db_path,
            )

            goals = list_career_goals("bob_2", db_path=db_path)
            outline = generate_five_year_answer_outline(goals)
            self.assertTrue(outline["has_goals"])
            self.assertEqual([s["horizon_years"] for s in outline["sections"]], [1, 3, 5])
            self.assertIn("Full-Stack Developer", outline["concise_script"])
            self.assertIn("Tech Lead in Training", outline["concise_script"])
            self.assertIn("Principal Product Architect", outline["concise_script"])
            self.assertGreater(outline["estimated_seconds"], 0)

            # Deleting 5-year goal updates outline automatically
            delete_career_goal(student_id="bob_2", goal_id=g5["id"], db_path=db_path)
            updated_outline = generate_five_year_answer_outline(list_career_goals("bob_2", db_path=db_path))
            self.assertEqual([s["horizon_years"] for s in updated_outline["sections"]], [1, 3])
            self.assertNotIn("Principal Product Architect", updated_outline["concise_script"])

    def test_goals_are_private_by_default_and_isolated_per_student(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "privacy.db")

            alice_goal = save_career_goal(
                student_id="alice",
                payload={
                    "horizon_years": 5,
                    "target_role": "ML Systems Engineer",
                    "skills": "PyTorch, Python",
                    "learning_focus": "inference optimization",
                },
                db_path=db_path,
            )
            self.assertTrue(alice_goal["is_private"])
            self.assertEqual(list_career_goals("bob", db_path=db_path), [])

            with self.assertRaises(CareerGoalsError) as ctx:
                update_career_goal(
                    student_id="bob",
                    goal_id=alice_goal["id"],
                    payload={"target_role": "Hijacked"},
                    db_path=db_path,
                )
            self.assertEqual(ctx.exception.status_code, 404)
            self.assertFalse(delete_career_goal(student_id="bob", goal_id=alice_goal["id"], db_path=db_path))

    def test_validation_rejects_invalid_horizon_or_missing_skills(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "val.db")
            with self.assertRaises(CareerGoalsError):
                save_career_goal(
                    student_id="u1",
                    payload={"horizon_years": 2, "target_role": "SDE", "skills": "Python", "learning_focus": "testing"},
                    db_path=db_path,
                )
            with self.assertRaises(CareerGoalsError):
                save_career_goal(
                    student_id="u1",
                    payload={"horizon_years": 1, "target_role": "SDE", "skills": "", "learning_focus": "testing"},
                    db_path=db_path,
                )

    def test_template_syntax_and_blueprint_registration(self):
        tpl_path = REPO_ROOT / "templates" / "career_goals.html"
        html = tpl_path.read_text(encoding="utf-8")
        Environment(autoescape=True).parse(html, name="templates/career_goals.html")

        for marker in (
            "Career Goals Planner",
            "goalHorizonSelect",
            "goalIsPrivateCheckbox",
            "savedCareerGoalsList",
            "spokenOutlineContainer",
            "Suggested Roadmap Tasks:",
        ):
            self.assertIn(marker, html)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("career_goals_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_career_goals_crud_and_isolation(self):
        import utils.career_goals_service as cg_mod
        from app import create_app

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False
            orig_db = cg_mod.Config.DATABASE_PATH
            cg_mod.Config.DATABASE_PATH = str(Path(tmp) / "flask_cg.db")
            try:
                c1 = app.test_client()
                with c1.session_transaction() as sess:
                    sess["user_id"] = "student_alpha"

                page = c1.get("/career-goals")
                self.assertEqual(page.status_code, 200)

                create_res = c1.post(
                    "/api/career-goals",
                    json={
                        "horizon_years": 1,
                        "target_role": "Backend Engineer",
                        "skills": "Python, SQL",
                        "learning_focus": "testing APIs cleanly",
                    },
                )
                self.assertEqual(create_res.status_code, 201)
                gid = create_res.get_json()["goal"]["id"]
                self.assertTrue(create_res.get_json()["goal"]["is_private"])
                self.assertTrue(create_res.get_json()["answer_outline"]["has_goals"])

                c2 = app.test_client()
                with c2.session_transaction() as sess:
                    sess["user_id"] = "student_beta"
                self.assertEqual(c2.get("/api/career-goals").get_json()["goals"], [])
                self.assertEqual(c2.delete(f"/api/career-goals/{gid}").status_code, 404)

                upd_res = c1.put(f"/api/career-goals/{gid}", json={"target_role": "Cloud Backend Engineer"})
                self.assertEqual(upd_res.status_code, 200)
                self.assertEqual(upd_res.get_json()["goal"]["target_role"], "Cloud Backend Engineer")

                del_res = c1.delete(f"/api/career-goals/{gid}")
                self.assertEqual(del_res.status_code, 200)
                self.assertFalse(del_res.get_json()["answer_outline"]["has_goals"])
            finally:
                cg_mod.Config.DATABASE_PATH = orig_db


if __name__ == "__main__":
    unittest.main()
