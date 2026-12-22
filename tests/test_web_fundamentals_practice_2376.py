"""
Tests for Core Web Fundamentals Practice (#2376).
"""

from pathlib import Path
import unittest

from utils.web_fundamentals_service import (
    evaluate_explain_aloud,
    filter_web_fundamentals_questions,
    get_web_fundamentals_catalog,
    load_web_fundamentals_bank,
    score_web_fundamentals_quiz,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

try:
    from jinja2 import Environment

    _HAS_JINJA2 = True
except Exception:
    _HAS_JINJA2 = False

try:
    from utils.topic_practice_service import (
        generate_topic_interview_question,
        get_supported_topics,
    )

    _HAS_TOPIC_SERVICE = True
except Exception as exc:
    _HAS_TOPIC_SERVICE = False
    _TOPIC_SERVICE_ERR = str(exc)

try:
    from app import app

    _HAS_FLASK_APP = True
except Exception as exc:
    _HAS_FLASK_APP = False
    _FLASK_ERR = str(exc)


class TestWebFundamentalsCatalogAndFiltering(unittest.TestCase):
    def test_at_least_50_questions_with_model_answers_and_four_core_topics(self):
        bank = load_web_fundamentals_bank()
        questions = bank["questions"]
        self.assertGreaterEqual(len(questions), 50)

        topic_keys = {t["key"] for t in bank["topics"]}
        self.assertEqual(
            topic_keys,
            {"semantic_html", "css_layout", "js_closures_async", "dom_rendering"},
        )

        seen_ids = set()
        for q in questions:
            self.assertNotIn(q["id"], seen_ids)
            seen_ids.add(q["id"])
            self.assertIn(q["topic"], topic_keys)
            self.assertIn(q["difficulty"], ("easy", "medium", "hard"))
            self.assertTrue(str(q["question"]).strip())
            self.assertTrue(str(q["model_answer"]).strip())
            self.assertEqual(len(q["choices"]), 4)
            self.assertGreaterEqual(q["correct_index"], 0)
            self.assertLess(q["correct_index"], 4)
            self.assertGreaterEqual(len(q["key_concepts"]), 2)

    def test_questions_filter_by_topic_and_difficulty(self):
        catalog = get_web_fundamentals_catalog()
        self.assertGreaterEqual(catalog["total_questions"], 50)
        for diff in ("easy", "medium", "hard"):
            filtered = filter_web_fundamentals_questions(difficulty=diff)
            self.assertGreater(len(filtered), 0)
            self.assertTrue(all(q["difficulty"] == diff for q in filtered))

        for topic in ("semantic_html", "css_layout", "js_closures_async", "dom_rendering"):
            by_topic = filter_web_fundamentals_questions(topic=topic)
            self.assertGreater(len(by_topic), 0)
            self.assertTrue(all(q["topic"] == topic for q in by_topic))

            combo = filter_web_fundamentals_questions(topic=topic, difficulty="medium")
            self.assertGreater(len(combo), 0)
            self.assertTrue(
                all(q["topic"] == topic and q["difficulty"] == "medium" for q in combo)
            )

        with self.assertRaises(ValueError):
            filter_web_fundamentals_questions(topic="unknown_topic")
        with self.assertRaises(ValueError):
            filter_web_fundamentals_questions(difficulty="impossible")

    def test_quiz_scores_deterministically_without_ai_call(self):
        questions = filter_web_fundamentals_questions(topic="js_closures_async")
        first_three = questions[:3]
        wrong_idx = (first_three[2]["correct_index"] + 1) % 4
        submission = [
            {"question_id": first_three[0]["id"], "selected_index": first_three[0]["correct_index"]},
            {"question_id": first_three[1]["id"], "selected_index": first_three[1]["correct_index"]},
            {"question_id": first_three[2]["id"], "selected_index": wrong_idx},
        ]
        result = score_web_fundamentals_quiz(submission)
        self.assertTrue(result["scored_without_ai"])
        self.assertEqual(result["correct_count"], 2)
        self.assertEqual(result["total_questions"], 3)
        self.assertEqual(result["percentage"], 67)
        self.assertTrue(result["results"][0]["is_correct"])
        self.assertFalse(result["results"][2]["is_correct"])
        self.assertTrue(result["results"][2]["model_answer"])

    def test_explain_aloud_checks_concepts_and_reveals_model_answer(self):
        questions = filter_web_fundamentals_questions(topic="semantic_html")
        target = questions[0]
        matched_attempt = " ".join(target["key_concepts"])
        feedback = evaluate_explain_aloud(target["id"], matched_attempt)
        self.assertTrue(feedback["scored_without_ai"])
        self.assertEqual(feedback["coverage_pct"], 100)
        self.assertEqual(feedback["model_answer"], target["model_answer"])

        empty_feedback = evaluate_explain_aloud(target["id"], "")
        self.assertEqual(empty_feedback["coverage_pct"], 0)
        self.assertEqual(len(empty_feedback["missed_concepts"]), len(target["key_concepts"]))


class TestWebFundamentalsIntegrationAndTemplates(unittest.TestCase):
    def test_subject_practice_catalog_defines_web_fundamentals_topic(self):
        src = (REPO_ROOT / "utils" / "topic_practice_service.py").read_text(encoding="utf-8")
        self.assertIn('"web_fundamentals"', src)
        self.assertIn("Core Web Fundamentals", src)

    def test_blueprint_template_and_navigation_wiring(self):
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("from blueprints.web_fundamentals import web_fundamentals_bp", routes_init)
        self.assertIn("app.register_blueprint(web_fundamentals_bp)", routes_init)

        tpl = (REPO_ROOT / "templates" / "web_fundamentals.html").read_text(encoding="utf-8")
        self.assertIn("btnModeQuiz", tpl)
        self.assertIn("btnModeExplain", tpl)
        self.assertIn("wfDifficultySelect", tpl)
        self.assertIn("wfTopicFilters", tpl)
        self.assertIn("web_fundamentals.js", tpl)

        idx_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/web-fundamentals"', idx_html)

    @unittest.skipUnless(_HAS_JINJA2, "jinja2 not installed")
    def test_template_parses_cleanly_in_jinja2(self):
        env = Environment()
        env.parse((REPO_ROOT / "templates" / "web_fundamentals.html").read_text(encoding="utf-8"))

    @unittest.skipUnless(
        _HAS_TOPIC_SERVICE,
        f"topic_practice_service runtime unavailable locally: {_TOPIC_SERVICE_ERR if not _HAS_TOPIC_SERVICE else ''}",
    )
    def test_topic_practice_service_includes_web_fundamentals(self):
        catalog = get_supported_topics()
        keys = {t["key"] for t in catalog["topics"]}
        self.assertIn("web_fundamentals", keys)
        q = generate_topic_interview_question(topic="web_fundamentals", difficulty="medium")
        self.assertEqual(q["topic_key"], "web_fundamentals")

    @unittest.skipUnless(
        _HAS_FLASK_APP,
        f"Flask runtime unavailable locally: {_FLASK_ERR if not _HAS_FLASK_APP else ''}",
    )
    def test_web_fundamentals_endpoints(self):
        app.config["TESTING"] = True
        with app.test_client() as client:
            page = client.get("/web-fundamentals?topic=css_layout&difficulty=easy")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"Core Web Fundamentals Practice", page.data)

            api_q = client.get("/api/web-fundamentals/questions?topic=dom_rendering&difficulty=hard")
            self.assertEqual(api_q.status_code, 200)
            data = api_q.get_json()
            self.assertTrue(data["success"])
            self.assertGreater(data["count"], 0)
            first_q = data["questions"][0]

            score_res = client.post(
                "/api/web-fundamentals/quiz/score",
                json={"answers": [{"question_id": first_q["id"], "selected_index": first_q["correct_index"]}]},
            )
            self.assertEqual(score_res.status_code, 200)
            scored = score_res.get_json()
            self.assertTrue(scored["scored_without_ai"])
            self.assertEqual(scored["percentage"], 100)


if __name__ == "__main__":
    unittest.main()
