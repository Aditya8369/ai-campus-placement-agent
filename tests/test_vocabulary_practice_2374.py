"""
Tests for Vocabulary Builder & Spaced-Repetition Daily Quiz (#2374).
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from utils.vocab_practice_service import (
    INTERVAL_LADDER_DAYS,
    get_daily_vocab_quiz,
    get_vocab_catalog,
    load_vocab_bank,
    record_vocab_quiz_answer,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

try:
    from jinja2 import Environment

    _HAS_JINJA2 = True
except Exception:
    _HAS_JINJA2 = False

try:
    from app import app

    _HAS_FLASK_APP = True
except Exception as exc:
    _HAS_FLASK_APP = False
    _FLASK_ERR = str(exc)


class TestVocabularyCatalogAndSpacedRepetition(unittest.TestCase):
    def test_at_least_200_words_with_meanings_examples_and_business_category(self):
        bank = load_vocab_bank()
        words = bank["words"]
        self.assertGreaterEqual(len(words), 200)

        cat_keys = {c["key"] for c in bank["categories"]}
        self.assertIn("business_interview", cat_keys)

        seen_ids = set()
        seen_words = set()
        for entry in words:
            self.assertNotIn(entry["id"], seen_ids)
            seen_ids.add(entry["id"])
            lower_w = entry["word"].strip().lower()
            self.assertNotIn(lower_w, seen_words)
            seen_words.add(lower_w)
            self.assertIn(entry["category"], cat_keys)
            self.assertTrue(str(entry["meaning"]).strip())
            self.assertTrue(str(entry["example"]).strip())
            self.assertTrue(str(entry["common_confusions"]).strip())

    def test_daily_quiz_adapts_via_spaced_repetition_and_tracks_student_streak(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/vocab_test.db"
            day1 = datetime(2026, 5, 1, 9, 0, tzinfo=timezone.utc)

            # Day 1 quiz for student A in business_interview
            quiz_a = get_daily_vocab_quiz(
                student_id="alice",
                category="business_interview",
                count=5,
                now=day1,
                db_path=db_path,
            )
            self.assertTrue(quiz_a["scored_without_ai"])
            self.assertEqual(len(quiz_a["quiz_items"]), 5)
            first_word = quiz_a["quiz_items"][0]
            second_word = quiz_a["quiz_items"][1]

            # Answer 1st word correctly -> interval 1 day, streak 1
            res1 = record_vocab_quiz_answer(
                "alice",
                first_word["word_id"],
                selected_meaning=first_word["meaning"],
                now=day1,
                db_path=db_path,
            )
            self.assertTrue(res1["is_correct"])
            self.assertEqual(res1["word_progress"]["interval_days"], INTERVAL_LADDER_DAYS[0])
            self.assertEqual(res1["word_progress"]["mastery_status"], "learning")
            self.assertEqual(res1["student_stats"]["current_streak"], 1)

            # Answer 2nd word wrong -> interval 0, needs_review, queued immediately ahead of unseen words
            wrong_choice = next(c for c in second_word["choices"] if c != second_word["meaning"])
            res2 = record_vocab_quiz_answer(
                "alice",
                second_word["word_id"],
                selected_meaning=wrong_choice,
                now=day1,
                db_path=db_path,
            )
            self.assertFalse(res2["is_correct"])
            self.assertEqual(res2["word_progress"]["interval_days"], 0)
            self.assertEqual(res2["word_progress"]["mastery_status"], "needs_review")
            # Same-day second answer keeps streak at 1
            self.assertEqual(res2["student_stats"]["current_streak"], 1)
            self.assertEqual(res2["student_stats"]["total_answered"], 2)
            self.assertEqual(res2["student_stats"]["total_correct"], 1)

            # Verify wrong word surfaces first in adaptive daily quiz
            adaptive = get_daily_vocab_quiz(
                student_id="alice",
                category="business_interview",
                count=5,
                now=day1,
                db_path=db_path,
            )
            self.assertEqual(adaptive["quiz_items"][0]["word_id"], second_word["word_id"])
            self.assertTrue(adaptive["quiz_items"][0]["is_due"])

            # Verify per-student isolation (Bob has 0 streak and unseen words)
            bob_catalog = get_vocab_catalog(student_id="bob", db_path=db_path)
            self.assertEqual(bob_catalog["student_stats"]["current_streak"], 0)
            self.assertEqual(bob_catalog["student_stats"]["total_answered"], 0)

            # Day 2 (consecutive day): streak advances to 2, and answering 1st word reaches 3 days & mastered
            day2 = day1 + timedelta(days=1)
            res3 = record_vocab_quiz_answer(
                "alice",
                first_word["word_id"],
                selected_meaning=first_word["meaning"],
                now=day2,
                db_path=db_path,
            )
            self.assertEqual(res3["word_progress"]["interval_days"], INTERVAL_LADDER_DAYS[1])
            self.assertEqual(res3["word_progress"]["mastery_status"], "mastered")
            self.assertEqual(res3["student_stats"]["current_streak"], 2)
            self.assertEqual(res3["student_stats"]["longest_streak"], 2)

            # Day 5 (gap > 1 day): daily streak resets to 1, longest stays 2
            day5 = day1 + timedelta(days=4)
            res4 = record_vocab_quiz_answer(
                "alice",
                first_word["word_id"],
                selected_meaning=first_word["meaning"],
                now=day5,
                db_path=db_path,
            )
            self.assertEqual(res4["student_stats"]["current_streak"], 1)
            self.assertEqual(res4["student_stats"]["longest_streak"], 2)


class TestVocabularyIntegrationAndTemplates(unittest.TestCase):
    def test_blueprint_template_and_navigation_wiring(self):
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("from blueprints.vocabulary_practice import vocabulary_practice_bp", routes_init)
        self.assertIn("app.register_blueprint(vocabulary_practice_bp)", routes_init)

        tpl = (REPO_ROOT / "templates" / "vocabulary_practice.html").read_text(encoding="utf-8")
        self.assertIn("vocabCurrentStreak", tpl)
        self.assertIn("vocabQuizCardBody", tpl)
        self.assertIn("vocabulary_practice.js", tpl)

        idx = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/vocabulary"', idx)

    @unittest.skipUnless(_HAS_JINJA2, "jinja2 not installed")
    def test_template_parses_cleanly_in_jinja2(self):
        env = Environment()
        env.parse((REPO_ROOT / "templates" / "vocabulary_practice.html").read_text(encoding="utf-8"))

    @unittest.skipUnless(
        _HAS_FLASK_APP,
        f"Flask runtime unavailable locally: {_FLASK_ERR if not _HAS_FLASK_APP else ''}",
    )
    def test_vocabulary_routes(self):
        app.config["TESTING"] = True
        with app.test_client() as client:
            page = client.get("/vocabulary?category=business_interview")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"Vocabulary Practice", page.data)

            quiz_res = client.get("/api/vocabulary/daily-quiz?category=business_interview&count=4")
            self.assertEqual(quiz_res.status_code, 200)
            quiz_data = quiz_res.get_json()
            self.assertTrue(quiz_data["success"])
            self.assertEqual(len(quiz_data["quiz_items"]), 4)


if __name__ == "__main__":
    unittest.main()
