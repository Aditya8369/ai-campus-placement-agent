"""
Tests for Issue #2384: Quantified Resume Bullet Wizard.
"""

from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

from jinja2 import Environment

from utils.bullet_quantifier_service import (
    METRIC_QUESTIONS,
    BulletQuantifierError,
    generate_quantified_bullets,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)


class TestBulletQuantifier2384(unittest.TestCase):
    def test_questions_cover_five_metrics(self):
        ids = [q["id"] for q in METRIC_QUESTIONS]
        self.assertEqual(ids, ["scale", "users", "time_saved", "accuracy", "team_size"])

    def test_generates_two_options_without_ai_or_invented_numbers(self):
        payload = {
            "task_action": "built a placement analytics webhook cache",
            "tools": "Python, FastAPI, Redis",
            "scale": "12,000 events/min",
            "users": "450 students",
            "time_saved": "38% latency reduction",
            "accuracy": "99.9% uptime",
            "team_size": "4 engineers",
        }
        res = generate_quantified_bullets(payload)
        self.assertTrue(res["deterministic"])
        self.assertFalse(res["ai_used"])
        self.assertTrue(res["used_fallback_template"])
        self.assertEqual(len(res["options"]), 2)
        self.assertNotEqual(res["options"][0]["text"], res["options"][1]["text"])
        self.assertFalse(res["has_guesses"])

        # Assert zero numbers were invented beyond those supplied
        allowed_number_tokens = set(re.findall(r"\d+(?:[.,]\d+)?", " ".join(payload.values())))
        for opt in res["options"]:
            found_nums = set(re.findall(r"\d+(?:[.,]\d+)?", opt["text"]))
            self.assertTrue(
                found_nums.issubset(allowed_number_tokens),
                msg=f"Unexpected number tokens {found_nums - allowed_number_tokens} in {opt['text']!r}",
            )

    def test_unknown_values_are_omitted_and_fallback_template_works_without_ai(self):
        # Partial unknowns: omit accuracy, users, team_size cleanly
        partial = generate_quantified_bullets(
            {
                "task_action": "worked on automated fee receipt verification",
                "tools": "Python, SQLite",
                "scale": "2,500 receipts",
                "users": "unknown",
                "time_saved": "4 hours/week",
                "accuracy": "N/A",
                "team_size": "",
            }
        )
        self.assertEqual(set(partial["omitted_fields"]), {"users", "accuracy", "team_size"})
        for opt in partial["options"]:
            nums = set(re.findall(r"\d+(?:[.,]\d+)?", opt["text"]))
            self.assertTrue(nums.issubset({"2,500", "4"}))
            self.assertNotIn("unknown", opt["text"].lower())
            self.assertNotIn("n/a", opt["text"].lower())

        # All five metrics unknown -> deterministic fallback still returns 2 truthful bullets with zero digits
        all_unknown = generate_quantified_bullets(
            {
                "task_action": "helped with student interview scheduling portal",
                "tools": "Flask, PostgreSQL",
                "scale": "not sure",
                "users": "",
                "time_saved": "unknown",
                "accuracy": "none",
                "team_size": "?",
            }
        )
        self.assertFalse(all_unknown["ai_used"])
        self.assertTrue(all_unknown["used_fallback_template"])
        self.assertEqual(len(all_unknown["omitted_fields"]), 5)
        for opt in all_unknown["options"]:
            self.assertEqual(re.findall(r"\d+", opt["text"]), [])
            self.assertIn("Flask, PostgreSQL", opt["text"])

    def test_flags_guesses_and_explicit_estimates(self):
        res = generate_quantified_bullets(
            {
                "task_action": "optimized SQL search indexing",
                "scale": "~10,000 rows",
                "users": "300 students",
                "users_is_guess": True,
                "time_saved": "roughly 40% faster queries",
                "accuracy": "",
                "team_size": "",
            }
        )
        self.assertTrue(res["has_guesses"])
        flagged_fields = {g["field"] for g in res["flagged_guesses"]}
        self.assertEqual(flagged_fields, {"scale", "users", "time_saved"})

    def test_rejects_missing_or_tiny_task_action(self):
        with self.assertRaises(BulletQuantifierError):
            generate_quantified_bullets({"task_action": ""})
        with self.assertRaises(BulletQuantifierError):
            generate_quantified_bullets({"task_action": "hi"})

    def test_template_has_edit_and_copy_controls_and_blueprint_registered(self):
        tpl_path = REPO_ROOT / "templates" / "bullet_quantifier.html"
        html = tpl_path.read_text(encoding="utf-8")
        Environment(autoescape=True).parse(html, name="templates/bullet_quantifier.html")

        for marker in (
            "Quantified Resume Bullet Wizard",
            "finalEditableBullet",
            "btnCopyFinalQuantBullet",
            "btn-use-quant-opt",
            "guessFlagsContainer",
        ):
            self.assertIn(marker, html)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("bullet_quantifier_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_bullet_quantifier_endpoints(self):
        from app import create_app

        app = create_app()
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        client = app.test_client()

        page = client.get("/bullet-quantifier")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Quantified Resume Bullet Wizard", page.data)

        qs = client.get("/api/bullet-quantifier/questions")
        self.assertEqual(qs.status_code, 200)
        self.assertEqual(len(qs.get_json()["questions"]), 5)

        gen = client.post(
            "/api/bullet-quantifier/generate",
            json={
                "task_action": "Built CI linter script",
                "scale": "120 files",
                "time_saved": "about 2 hours/week",
            },
        )
        self.assertEqual(gen.status_code, 200)
        data = gen.get_json()
        self.assertEqual(len(data["options"]), 2)
        self.assertTrue(data["has_guesses"])


if __name__ == "__main__":
    unittest.main()
