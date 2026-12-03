"""
Unit and integration tests for Milestone Achievement Badges & Public Showcase (#1222).
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow running pure-Python tests cleanly in environments without python-dotenv.
if "dotenv" not in sys.modules:
    try:
        import dotenv  # type: ignore  # noqa: F401
    except ImportError:
        stub_dotenv = types.ModuleType("dotenv")
        stub_dotenv.load_dotenv = lambda *args, **kwargs: False
        sys.modules["dotenv"] = stub_dotenv

try:
    import flask  # type: ignore  # noqa: F401
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

try:
    from bs4 import BeautifulSoup  # type: ignore
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False

from db.migrations import (
    _migration_001_core_schema,
    _migration_006_tokens_and_streaks,
    _migration_022_achievement_badges,
)
from utils.achievement_badge_service import (
    DEFAULT_BADGES_PATH,
    DEFAULT_BADGES_SCHEMA_PATH,
    evaluate_and_award_badges,
    evaluate_badge_rule,
    get_public_student_badges,
    get_student_badges_summary,
    load_badge_definitions,
    set_badge_public_visibility,
    validate_badge_definitions_data,
    validate_badge_definitions_file,
)


class TestAchievementBadgesSchema(unittest.TestCase):
    """Validates data/achievement_badges.json against schema rules."""

    def test_default_badges_file_passes_strict_validation(self) -> None:
        result = validate_badge_definitions_file(
            data_path=DEFAULT_BADGES_PATH,
            schema_path=DEFAULT_BADGES_SCHEMA_PATH,
        )
        self.assertTrue(result["valid"], f"Validation errors: {result['errors']}")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["warnings"], [])
        self.assertGreaterEqual(result["badge_count"], 6)

    def test_validator_rejects_duplicate_ids_and_invalid_threshold(self) -> None:
        with open(DEFAULT_BADGES_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        data["badges"][1]["id"] = data["badges"][0]["id"]
        data["badges"][0]["rule"]["threshold"] = 0
        res = validate_badge_definitions_data(data)
        self.assertFalse(res["valid"])
        err_text = "\n".join(res["errors"])
        self.assertIn("Duplicate badge id", err_text)
        self.assertIn("threshold must be an integer >= 1", err_text)


class TestAchievementBadgeRulesAndPersistence(unittest.TestCase):
    """Tests each badge rule, quality guards, once-only awarding, and public visibility toggles."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "badges_test.db")
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        cur = self.conn.cursor()
        _migration_001_core_schema(cur)
        _migration_006_tokens_and_streaks(cur)
        _migration_022_achievement_badges(cur)
        # Re-run to verify idempotency
        _migration_022_achievement_badges(cur)
        self.conn.commit()
        self.rules_by_id = {b["id"]: b["rule"] for b in load_badge_definitions()}

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_individual_badge_rules_enforce_quality_thresholds(self) -> None:
        # 1. first_analysis
        self.assertFalse(evaluate_badge_rule(self.rules_by_id["first_analysis"], {"completed_analyses_count": 0}))
        self.assertTrue(evaluate_badge_rule(self.rules_by_id["first_analysis"], {"completed_analyses_count": 1}))

        # 2. ats_strong_resume (> 75 strictly)
        self.assertFalse(evaluate_badge_rule(self.rules_by_id["ats_strong_resume"], {"best_ats_score": 75}))
        self.assertTrue(evaluate_badge_rule(self.rules_by_id["ats_strong_resume"], {"best_ats_score": 76}))

        # 3. score_improver (>= 10)
        self.assertFalse(evaluate_badge_rule(self.rules_by_id["score_improver"], {"max_ats_improvement": 9}))
        self.assertTrue(evaluate_badge_rule(self.rules_by_id["score_improver"], {"max_ats_improvement": 10}))

        # 4. streak_7_days (>= 7)
        self.assertFalse(evaluate_badge_rule(self.rules_by_id["streak_7_days"], {"longest_or_current_streak": 6}))
        self.assertTrue(evaluate_badge_rule(self.rules_by_id["streak_7_days"], {"longest_or_current_streak": 7}))

        # 5. ten_mock_interviews (>= 10 completed)
        self.assertFalse(evaluate_badge_rule(self.rules_by_id["ten_mock_interviews"], {"completed_mock_interviews": 9}))
        self.assertTrue(evaluate_badge_rule(self.rules_by_id["ten_mock_interviews"], {"completed_mock_interviews": 10}))

        # 6. first_offer_logged (>= 1)
        self.assertFalse(evaluate_badge_rule(self.rules_by_id["first_offer_logged"], {"offers_logged_count": 0}))
        self.assertTrue(evaluate_badge_rule(self.rules_by_id["first_offer_logged"], {"offers_logged_count": 1}))

    def test_sql_metric_collection_rejects_quantity_over_quality(self) -> None:
        sid = "stu_quality_check"
        cur = self.conn.cursor()

        # Multiple low-score analyses, 12 incomplete mock interviews, and 15 rejected/applied apps
        for idx in range(3):
            cur.execute(
                """
                INSERT INTO analyses (id, resume_filename, company_name, job_description, results_json, student_id, created_at)
                VALUES (?, 'r.pdf', 'Acme', 'JD', ?, ?, ?)
                """,
                (f"an-{idx}", json.dumps({"resume_analysis": {"ats_score": 65 - idx}}), sid, f"2026-12-01 00:0{idx}:00"),
            )
        for idx in range(12):
            cur.execute(
                """
                INSERT INTO interviews (id, analysis_id, current_question_index, questions_json, answers_json, completed)
                VALUES (?, 'an-0', 1, '[]', '[]', 0)
                """,
                (f"int-incomplete-{idx}",),
            )
        cur.execute(
            """
            INSERT INTO job_applications (id, student_id, company_name, role_title, status, application_date)
            VALUES ('app-1', ?, 'Acme', 'SDE', 'Applied', '2026-12-01')
            """,
            (sid,),
        )
        self.conn.commit()

        res = evaluate_and_award_badges(sid, conn=self.conn)
        awarded_ids = {item["badge_id"] for item in res["newly_awarded"]}
        # Only first_analysis earns a badge; low scores, regressive scores, incomplete mocks, and 'Applied' status do NOT.
        self.assertEqual(awarded_ids, {"first_analysis"})

    def test_badges_awarded_once_and_public_visibility_controlled_per_badge(self) -> None:
        sid = "stu_award_once"
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO analyses (id, resume_filename, company_name, job_description, results_json, student_id, created_at)
            VALUES ('a1', 'r.pdf', 'Acme', 'JD', ?, ?, '2026-12-01 10:00:00'),
                   ('a2', 'r.pdf', 'Acme', 'JD', ?, ?, '2026-12-02 10:00:00')
            """,
            (
                json.dumps({"resume_analysis": {"ats_score": 64}}),
                sid,
                json.dumps({"resume_analysis": {"ats_score": 80}}),
                sid,
            ),
        )
        cur.execute(
            """
            INSERT INTO student_streaks (student_id, current_streak, longest_streak, total_active_days)
            VALUES (?, 7, 7, 7)
            """,
            (sid,),
        )
        for idx in range(10):
            cur.execute(
                """
                INSERT INTO interviews (id, analysis_id, current_question_index, questions_json, answers_json, completed)
                VALUES (?, 'a1', 5, '[]', '[]', 1)
                """,
                (f"int-done-{idx}",),
            )
        cur.execute(
            """
            INSERT INTO job_applications (id, student_id, company_name, role_title, status, application_date)
            VALUES ('offer-1', ?, 'Acme', 'SDE', 'Selected', '2026-12-03')
            """,
            (sid,),
        )
        self.conn.commit()

        first_eval = evaluate_and_award_badges(sid, conn=self.conn)
        self.assertEqual(len(first_eval["newly_awarded"]), 6)
        self.assertEqual(first_eval["awarded_count"], 6)

        cur.execute(
            "SELECT earned_at FROM student_achievement_badges WHERE student_id = ? AND badge_id = 'first_analysis'",
            (sid,),
        )
        original_ts = cur.fetchone()[0]

        # Re-evaluating must award zero duplicates and keep original earned_at timestamp intact
        second_eval = evaluate_and_award_badges(sid, conn=self.conn)
        self.assertEqual(second_eval["newly_awarded"], [])
        self.assertEqual(second_eval["awarded_count"], 6)
        cur.execute(
            "SELECT COUNT(*), MIN(earned_at) FROM student_achievement_badges WHERE student_id = ? AND badge_id = 'first_analysis'",
            (sid,),
        )
        count_row = cur.fetchone()
        self.assertEqual(count_row[0], 1)
        self.assertEqual(count_row[1], original_ts)

        # Public visibility defaults to hidden; student enables specific badges explicitly
        self.assertEqual(get_public_student_badges(sid, conn=self.conn), [])
        set_badge_public_visibility(sid, "ats_strong_resume", True, conn=self.conn)
        set_badge_public_visibility(sid, "first_offer_logged", True, conn=self.conn)

        public_badges = get_public_student_badges(sid, conn=self.conn)
        self.assertEqual({b["id"] for b in public_badges}, {"ats_strong_resume", "first_offer_logged"})

        # Toggling off hides it again
        set_badge_public_visibility(sid, "ats_strong_resume", False, conn=self.conn)
        self.assertEqual(
            [b["id"] for b in get_public_student_badges(sid, conn=self.conn)],
            ["first_offer_logged"],
        )

        # Cannot expose a badge not earned by the student
        with self.assertRaises(LookupError):
            set_badge_public_visibility("stu_no_badges", "first_offer_logged", True, conn=self.conn)


@unittest.skipUnless(HAS_BS4, "BeautifulSoup required for UI template checks")
class TestAchievementBadgeTemplates(unittest.TestCase):
    """Validates profile and public portfolio badge templates."""

    def test_profile_and_public_portfolio_contain_badge_containers(self) -> None:
        profile_html = (PROJECT_ROOT / "templates" / "profile.html").read_text(encoding="utf-8")
        public_html = (PROJECT_ROOT / "templates" / "public_portfolio.html").read_text(encoding="utf-8")
        self.assertIn("achievementBadgesSection", profile_html)
        self.assertIn("badge-public-toggle", profile_html)
        self.assertIn("publicMilestoneBadgesSection", public_html)


@unittest.skipUnless(HAS_FLASK, "Flask is required for route integration tests")
class TestAchievementBadgeRoutes(unittest.TestCase):
    """Tests /api/badges and /api/badges/visibility endpoints."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "badge_routes.db")

        import utils.database as db_mod
        from routes.auth import auth_bp

        self._orig_db_path = db_mod.DATABASE_PATH
        db_mod.DATABASE_PATH = self.db_path
        db_mod.init_database()

        self.app = flask.Flask(__name__)
        self.app.secret_key = "test-secret"
        self.app.register_blueprint(auth_bp)
        self.client = self.app.test_client()

        db_mod.save_analysis(
            analysis_id="route-badge-an-1",
            resume_filename="resume.pdf",
            company_name="Acme",
            job_description="JD",
            results_dict={"resume_analysis": {"ats_score": 82}, "job_match": {"match_percentage": 80}},
            student_id="default_student",
        )

    def tearDown(self) -> None:
        import utils.database as db_mod
        db_mod.DATABASE_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def test_badges_api_lists_earned_and_toggles_visibility(self) -> None:
        resp = self.client.get("/api/badges")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        earned = {b["id"]: b for b in data["badges"] if b["earned"]}
        self.assertIn("first_analysis", earned)
        self.assertIn("ats_strong_resume", earned)

        vis_resp = self.client.post(
            "/api/badges/visibility",
            json={"badge_id": "ats_strong_resume", "is_public": True},
        )
        self.assertEqual(vis_resp.status_code, 200)
        self.assertTrue(vis_resp.get_json()["is_public"])


if __name__ == "__main__":
    unittest.main()
