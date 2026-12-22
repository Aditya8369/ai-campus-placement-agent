"""
Tests for Issue #2387: Company Culture Fit Questionnaire & Ranking.
"""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from jinja2 import Environment

from utils.company_culture_fit_service import (
    DATA_FILE_PATH,
    CompanyCultureFitError,
    evaluate_culture_fit,
    get_default_questionnaire_state,
    load_company_culture_data,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)


class TestCompanyCultureFit2387(unittest.TestCase):
    def test_curated_dataset_includes_sources_and_last_reviewed_dates(self):
        self.assertTrue(DATA_FILE_PATH.is_file())
        dataset = load_company_culture_data()
        date.fromisoformat(dataset["last_reviewed"])

        dim_ids = [d["id"] for d in dataset["dimensions"]]
        self.assertEqual(dim_ids, ["work_hours", "learning", "remote", "stability"])
        self.assertGreaterEqual(len(dataset["companies"]), 10)

        for comp in dataset["companies"]:
            self.assertTrue(comp["culture_notes"])
            self.assertTrue(comp["source"])
            date.fromisoformat(comp["last_reviewed"])

    def test_invalid_company_source_or_date_raises_validation_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_file = Path(tmp) / "bad_culture.json"
            payload = json.loads(DATA_FILE_PATH.read_text(encoding="utf-8"))
            payload["companies"][0]["source"] = ""
            bad_file.write_text(json.dumps(payload), encoding="utf-8")

            with self.assertRaises(CompanyCultureFitError):
                load_company_culture_data(data_path=bad_file)

    def test_ranking_is_deterministic_without_ai_and_has_visible_explanations(self):
        answers = {"work_hours": 5, "learning": 5, "remote": 4, "stability": 4}
        weights = {"work_hours": 5, "learning": 4, "remote": 4, "stability": 3}

        first = evaluate_culture_fit(answers, weights)
        second = evaluate_culture_fit(answers, weights)
        self.assertEqual(first, second)
        self.assertTrue(first["deterministic"])
        self.assertFalse(first["ai_used"])

        ranked = first["ranked_companies"]
        self.assertEqual([c["rank"] for c in ranked], list(range(1, len(ranked) + 1)))
        self.assertEqual(ranked[0]["name"], "Microsoft")

        for item in ranked:
            self.assertTrue(item["explanation_summary"])
            self.assertTrue(item["source"])
            self.assertTrue(item["last_reviewed"])
            self.assertEqual(set(item["breakdown"].keys()), {"work_hours", "learning", "remote", "stability"})

    def test_adjusting_weights_and_retaking_changes_ranking(self):
        # Student prefers strict work hours & high stability; weight stability heavily
        stability_focus = evaluate_culture_fit(
            answers={"work_hours": 5, "learning": 3, "remote": 2, "stability": 5},
            weights={"work_hours": 5, "learning": 1, "remote": 1, "stability": 5},
        )
        top_stable_names = [c["name"] for c in stability_focus["ranked_companies"][:3]]
        self.assertIn("TCS", top_stable_names)

        # Same student retakes prioritizing fast-paced intense learning/ownership over hours
        ownership_focus = evaluate_culture_fit(
            answers={"work_hours": 2, "learning": 5, "remote": 2, "stability": 3},
            weights={"work_hours": 4, "learning": 5, "remote": 3, "stability": 1},
        )
        self.assertEqual(ownership_focus["ranked_companies"][0]["name"], "Amazon")
        self.assertNotEqual(
            [c["id"] for c in stability_focus["ranked_companies"][:3]],
            [c["id"] for c in ownership_focus["ranked_companies"][:3]],
        )

        # Retake defaults cleanly validate
        defaults = get_default_questionnaire_state()
        reset_res = evaluate_culture_fit(defaults["answers"], defaults["weights"])
        self.assertGreater(reset_res["total_companies"], 0)

    def test_rejects_out_of_range_answers_or_weights(self):
        with self.assertRaises(CompanyCultureFitError):
            evaluate_culture_fit(answers={"work_hours": 7})
        with self.assertRaises(CompanyCultureFitError):
            evaluate_culture_fit(weights={"learning": -1})

    def test_template_syntax_and_blueprint_registration(self):
        tpl_path = REPO_ROOT / "templates" / "company_culture_fit.html"
        html = tpl_path.read_text(encoding="utf-8")
        Environment(autoescape=True).parse(html, name="templates/company_culture_fit.html")

        for marker in (
            "Company Culture Fit Questionnaire",
            "cultureFitForm",
            "btnRetakeCultureQuiz",
            "cultureResultsList",
            "Last reviewed:",
            "Why this ranking:",
        ):
            self.assertIn(marker, html)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("company_culture_fit_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_culture_fit_endpoints_and_retake(self):
        from app import create_app

        app = create_app()
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        client = app.test_client()

        page = client.get("/company-culture-fit")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Company Culture Fit Questionnaire", page.data)

        guide = client.get("/api/company-culture-fit/guide")
        self.assertEqual(guide.status_code, 200)
        self.assertFalse(guide.get_json()["ai_used"])

        eval_res = client.post(
            "/api/company-culture-fit/evaluate",
            json={
                "answers": {"work_hours": 2, "learning": 5, "remote": 2, "stability": 3},
                "weights": {"work_hours": 4, "learning": 5, "remote": 3, "stability": 1},
            },
        )
        self.assertEqual(eval_res.status_code, 200)
        self.assertEqual(eval_res.get_json()["ranked_companies"][0]["name"], "Amazon")

        reset_res = client.post("/api/company-culture-fit/reset")
        self.assertEqual(reset_res.status_code, 200)
        self.assertTrue(reset_res.get_json()["reset"])


if __name__ == "__main__":
    unittest.main()
