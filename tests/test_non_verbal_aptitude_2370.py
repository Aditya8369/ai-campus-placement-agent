"""
Tests for Non-Verbal Reasoning Inline SVG Practice (#2370).
"""

from pathlib import Path
import unittest

from utils.non_verbal_aptitude_service import (
    VALID_DIFFICULTIES,
    VALID_SUBTYPES,
    check_non_verbal_answer,
    filter_non_verbal_questions,
    get_non_verbal_catalog,
    load_non_verbal_bank,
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


class TestNonVerbalAptitudeCatalogAndScoring(unittest.TestCase):
    def test_at_least_30_svg_questions_across_three_subtypes_with_a11y_alternatives(self):
        bank = load_non_verbal_bank()
        questions = bank["questions"]
        self.assertGreaterEqual(len(questions), 30)

        seen_subtypes = set()
        seen_ids = set()
        for q in questions:
            self.assertNotIn(q["id"], seen_ids)
            seen_ids.add(q["id"])
            self.assertIn(q["subtype"], VALID_SUBTYPES)
            self.assertIn(q["difficulty"], VALID_DIFFICULTIES)
            seen_subtypes.add(q["subtype"])
            self.assertTrue(str(q["prompt"]).strip())
            self.assertTrue(str(q["explanation"]).strip())
            self.assertEqual(len(q["choices"]), 4)
            self.assertGreaterEqual(q["correct_index"], 0)
            self.assertLess(q["correct_index"], 4)

            # Verify inline SVG figures and screen-reader alternatives on choices and figures
            for choice in q["choices"]:
                self.assertIn("<svg ", choice["svg"])
                self.assertIn('role="img"', choice["svg"])
                self.assertIn("aria-label=", choice["svg"])
                self.assertIn("<title>", choice["svg"])
                self.assertTrue(str(choice["alt"]).strip())

            for fr in q.get("series_frames", []):
                self.assertIn("<svg ", fr["svg"])
                self.assertIn("<title>", fr["svg"])
                self.assertTrue(str(fr["alt"]).strip())

            if "prompt_figure" in q:
                pf = q["prompt_figure"]
                self.assertIn("<svg ", pf["svg"])
                self.assertIn('role="img"', pf["svg"])
                self.assertIn("<title>", pf["svg"])
                self.assertTrue(str(pf["alt"]).strip())

        self.assertEqual(seen_subtypes, set(VALID_SUBTYPES))

    def test_filtering_by_subtype_and_difficulty_and_answer_check_explanation(self):
        catalog = get_non_verbal_catalog()
        self.assertGreaterEqual(catalog["total_questions"], 30)

        for sub in VALID_SUBTYPES:
            subset = filter_non_verbal_questions(subtype=sub)
            self.assertGreaterEqual(len(subset), 10)
            self.assertTrue(all(q["subtype"] == sub for q in subset))

        for diff in VALID_DIFFICULTIES:
            diff_set = filter_non_verbal_questions(difficulty=diff)
            self.assertGreater(len(diff_set), 0)
            self.assertTrue(all(q["difficulty"] == diff for q in diff_set))

        first = filter_non_verbal_questions(subtype="mirror_image")[0]
        right_res = check_non_verbal_answer(first["id"], first["correct_index"])
        self.assertTrue(right_res["scored_without_ai"])
        self.assertTrue(right_res["is_correct"])
        self.assertEqual(right_res["explanation"], first["explanation"])

        wrong_idx = (first["correct_index"] + 1) % 4
        wrong_res = check_non_verbal_answer(first["id"], wrong_idx)
        self.assertFalse(wrong_res["is_correct"])
        self.assertEqual(wrong_res["explanation"], first["explanation"])

        with self.assertRaises(ValueError):
            filter_non_verbal_questions(subtype="invalid_subtype")
        with self.assertRaises(ValueError):
            filter_non_verbal_questions(difficulty="expert")

    def test_existing_aptitude_modes_and_templates_remain_intact(self):
        apt_tpl = (REPO_ROOT / "templates" / "aptitude.html").read_text(encoding="utf-8")
        self.assertIn("Timed Aptitude Practice", apt_tpl)
        self.assertIn('href="/aptitude/non-verbal"', apt_tpl)

        nv_tpl = (REPO_ROOT / "templates" / "non_verbal_aptitude.html").read_text(encoding="utf-8")
        self.assertIn("nvTimerDisplay", nv_tpl)
        self.assertIn("nvExplanationBox", nv_tpl)
        self.assertIn("non_verbal_aptitude.js", nv_tpl)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("from blueprints.non_verbal_aptitude import non_verbal_aptitude_bp", routes_init)
        self.assertIn("app.register_blueprint(non_verbal_aptitude_bp)", routes_init)

    @unittest.skipUnless(_HAS_JINJA2, "jinja2 not installed")
    def test_templates_parse_cleanly_in_jinja2(self):
        env = Environment()
        for rel in ("templates/non_verbal_aptitude.html", "templates/aptitude.html"):
            env.parse((REPO_ROOT / rel).read_text(encoding="utf-8"))

    @unittest.skipUnless(
        _HAS_FLASK_APP,
        f"Flask runtime unavailable locally: {_FLASK_ERR if not _HAS_FLASK_APP else ''}",
    )
    def test_non_verbal_aptitude_routes(self):
        app.config["TESTING"] = True
        with app.test_client() as client:
            page = client.get("/aptitude/non-verbal?subtype=odd_one_out")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"Non-Verbal Reasoning Aptitude Practice", page.data)

            api_q = client.get("/api/aptitude/non-verbal/questions?subtype=figure_series&difficulty=easy")
            self.assertEqual(api_q.status_code, 200)
            data = api_q.get_json()
            self.assertTrue(data["success"])
            q = data["questions"][0]

            chk = client.post(
                "/api/aptitude/non-verbal/check",
                json={"question_id": q["id"], "selected_index": q["correct_index"]},
            )
            self.assertEqual(chk.status_code, 200)
            self.assertTrue(chk.get_json()["is_correct"])
            self.assertTrue(chk.get_json()["explanation"])


if __name__ == "__main__":
    unittest.main()
