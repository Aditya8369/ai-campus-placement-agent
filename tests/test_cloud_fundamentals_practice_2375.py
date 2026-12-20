"""
Tests for Cloud Fundamentals Practice (#2375).
"""

from pathlib import Path
import unittest

from utils.cloud_fundamentals_service import (
    evaluate_cloud_spoken_answer,
    filter_cloud_fundamentals_questions,
    get_cloud_fundamentals_catalog,
    load_cloud_fundamentals_bank,
    score_cloud_fundamentals_quiz,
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


class TestCloudFundamentalsDataAndScoring(unittest.TestCase):
    def test_at_least_40_questions_with_explanations_and_resource_links(self):
        bank = load_cloud_fundamentals_bank()
        questions = bank["questions"]
        self.assertGreaterEqual(len(questions), 40)

        topic_keys = {t["key"] for t in bank["topics"]}
        self.assertEqual(
            topic_keys,
            {
                "cloud_models",
                "virtual_machines",
                "containers",
                "serverless",
                "storage",
                "networking",
            },
        )

        seen_ids = set()
        for q in questions:
            self.assertNotIn(q["id"], seen_ids)
            seen_ids.add(q["id"])
            self.assertIn(q["topic"], topic_keys)
            self.assertIn(q["difficulty"], ("easy", "medium", "hard"))
            self.assertTrue(str(q["question"]).strip())
            self.assertTrue(str(q["explanation"]).strip())
            self.assertTrue(str(q["resource_title"]).strip())
            self.assertTrue(str(q["resource_url"]).startswith("https://"))
            self.assertEqual(len(q["choices"]), 4)
            self.assertGreaterEqual(q["correct_index"], 0)
            self.assertLess(q["correct_index"], 4)
            self.assertGreaterEqual(len(q["key_concepts"]), 2)

    def test_questions_filter_by_topic_and_difficulty(self):
        catalog = get_cloud_fundamentals_catalog()
        self.assertGreaterEqual(catalog["total_questions"], 40)

        for topic in (
            "cloud_models",
            "virtual_machines",
            "containers",
            "serverless",
            "storage",
            "networking",
        ):
            filtered = filter_cloud_fundamentals_questions(topic=topic)
            self.assertGreater(len(filtered), 0)
            self.assertTrue(all(q["topic"] == topic for q in filtered))

        for diff in ("easy", "medium", "hard"):
            by_diff = filter_cloud_fundamentals_questions(difficulty=diff)
            self.assertGreater(len(by_diff), 0)
            self.assertTrue(all(q["difficulty"] == diff for q in by_diff))

        with self.assertRaises(ValueError):
            filter_cloud_fundamentals_questions(topic="unknown_cloud")
        with self.assertRaises(ValueError):
            filter_cloud_fundamentals_questions(difficulty="impossible")

    def test_quiz_scores_deterministically_without_ai_call(self):
        questions = filter_cloud_fundamentals_questions(topic="containers")
        sample = questions[:4]
        wrong_idx = (sample[3]["correct_index"] + 1) % 4
        submission = [
            {"question_id": sample[0]["id"], "selected_index": sample[0]["correct_index"]},
            {"question_id": sample[1]["id"], "selected_index": sample[1]["correct_index"]},
            {"question_id": sample[2]["id"], "selected_index": sample[2]["correct_index"]},
            {"question_id": sample[3]["id"], "selected_index": wrong_idx},
        ]
        result = score_cloud_fundamentals_quiz(submission)
        self.assertTrue(result["scored_without_ai"])
        self.assertEqual(result["correct_count"], 3)
        self.assertEqual(result["total_questions"], 4)
        self.assertEqual(result["percentage"], 75)
        self.assertTrue(result["results"][3]["explanation"])
        self.assertTrue(result["results"][3]["resource_url"].startswith("https://"))

    def test_spoken_mode_evaluates_concepts_with_explanation_and_resource(self):
        questions = filter_cloud_fundamentals_questions(topic="networking")
        target = questions[0]
        full_answer = " ".join(target["key_concepts"])
        fb = evaluate_cloud_spoken_answer(target["id"], full_answer)
        self.assertTrue(fb["scored_without_ai"])
        self.assertEqual(fb["coverage_pct"], 100)
        self.assertEqual(fb["explanation"], target["explanation"])
        self.assertEqual(fb["resource_url"], target["resource_url"])


class TestCloudFundamentalsIntegration(unittest.TestCase):
    def test_subject_practice_catalog_contains_cloud_fundamentals(self):
        src = (REPO_ROOT / "utils" / "topic_practice_service.py").read_text(encoding="utf-8")
        self.assertIn('"cloud_fundamentals"', src)
        self.assertIn("Cloud Fundamentals", src)

    def test_blueprint_template_and_navigation_wiring(self):
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("from blueprints.cloud_fundamentals import cloud_fundamentals_bp", routes_init)
        self.assertIn("app.register_blueprint(cloud_fundamentals_bp)", routes_init)

        tpl = (REPO_ROOT / "templates" / "cloud_fundamentals.html").read_text(encoding="utf-8")
        self.assertIn("btnCfModeQuiz", tpl)
        self.assertIn("btnCfModeSpoken", tpl)
        self.assertIn("cfSpokenResourceLink", tpl)
        self.assertIn("cloud_fundamentals.js", tpl)

        idx_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/cloud-fundamentals"', idx_html)

    @unittest.skipUnless(_HAS_JINJA2, "jinja2 not installed")
    def test_template_parses_cleanly_in_jinja2(self):
        env = Environment()
        env.parse((REPO_ROOT / "templates" / "cloud_fundamentals.html").read_text(encoding="utf-8"))

    @unittest.skipUnless(
        _HAS_TOPIC_SERVICE,
        f"topic_practice_service runtime unavailable locally: {_TOPIC_SERVICE_ERR if not _HAS_TOPIC_SERVICE else ''}",
    )
    def test_topic_practice_service_selects_cloud_fundamentals(self):
        catalog = get_supported_topics()
        keys = {t["key"] for t in catalog["topics"]}
        self.assertIn("cloud_fundamentals", keys)
        q = generate_topic_interview_question(topic="cloud_fundamentals", difficulty="medium")
        self.assertEqual(q["topic_key"], "cloud_fundamentals")

    @unittest.skipUnless(
        _HAS_FLASK_APP,
        f"Flask runtime unavailable locally: {_FLASK_ERR if not _HAS_FLASK_APP else ''}",
    )
    def test_cloud_fundamentals_http_routes(self):
        app.config["TESTING"] = True
        with app.test_client() as client:
            page = client.get("/cloud-fundamentals?topic=serverless&difficulty=easy")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"Cloud Fundamentals Practice", page.data)

            api_q = client.get("/api/cloud-fundamentals/questions?topic=storage&difficulty=medium")
            self.assertEqual(api_q.status_code, 200)
            data = api_q.get_json()
            self.assertTrue(data["success"])
            self.assertGreater(data["count"], 0)
            q = data["questions"][0]

            score_res = client.post(
                "/api/cloud-fundamentals/quiz/score",
                json={"answers": [{"question_id": q["id"], "selected_index": q["correct_index"]}]},
            )
            self.assertEqual(score_res.status_code, 200)
            scored = score_res.get_json()
            self.assertTrue(scored["scored_without_ai"])
            self.assertEqual(scored["percentage"], 100)


if __name__ == "__main__":
    unittest.main()
