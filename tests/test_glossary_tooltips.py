"""
Unit tests for Placement Glossary data file, case-insensitive search,
data-file-only extensibility, and keyboard/screen-reader tooltip support.
"""

import json
import os
import tempfile
import unittest

from utils.glossary_quiz_engine import (
    get_glossary_tooltip_entries,
    load_glossary_dataset,
    search_glossary_terms,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestGlossaryTooltips(unittest.TestCase):
    def test_glossary_data_file_contains_core_placement_terms(self):
        dataset = load_glossary_dataset(
            os.path.join(REPO_ROOT, "data", "placement_glossary.json")
        )
        by_acronym = {t["acronym"]: t for t in dataset["terms"]}
        for term in ("ATS", "CTC", "OA", "GD", "PI", "HR round"):
            self.assertIn(term, by_acronym)
            self.assertTrue(by_acronym[term]["full_name"])
            self.assertTrue(by_acronym[term]["definition"])

    def test_glossary_search_ignores_letter_case(self):
        path = os.path.join(REPO_ROOT, "data", "placement_glossary.json")
        lower_res = search_glossary_terms(search_query="ctc", dataset_path=path)
        upper_res = search_glossary_terms(search_query="CTC", dataset_path=path)
        self.assertEqual(lower_res["matched_count"], upper_res["matched_count"])
        self.assertGreaterEqual(lower_res["matched_count"], 1)

        hr_mixed = search_glossary_terms(search_query="Hr RoUnD", dataset_path=path)
        self.assertTrue(any(t["acronym"] == "HR round" for t in hr_mixed["terms"]))

    def test_new_terms_can_be_added_through_data_file_only(self):
        sample = {
            "schema_version": "1.0",
            "categories": {"campus_hr_comp": "Campus Hiring"},
            "terms": [
                {
                    "id": "ppi",
                    "acronym": "PPI",
                    "full_name": "Pre-Placement Interview",
                    "category": "campus_hr_comp",
                    "definition": "An early interview invitation earned from an internship or hackathon.",
                }
            ],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(sample, tmp)
            tmp_path = tmp.name

        try:
            search_res = search_glossary_terms(search_query="ppi", dataset_path=tmp_path)
            self.assertEqual(search_res["matched_count"], 1)
            self.assertEqual(search_res["terms"][0]["full_name"], "Pre-Placement Interview")

            tooltip_entries = get_glossary_tooltip_entries(dataset_path=tmp_path)
            self.assertEqual(len(tooltip_entries), 1)
            self.assertEqual(tooltip_entries[0]["acronym"], "PPI")
        finally:
            os.remove(tmp_path)

    def test_tooltip_js_css_and_templates_support_keyboard_and_screen_readers(self):
        with open(os.path.join(REPO_ROOT, "static", "js", "glossary_tooltips.js"), "r", encoding="utf-8") as f:
            js = f.read()
        for token in (
            'role", "tooltip"',
            "aria-describedby",
            "aria-label",
            'tabindex", "0"',
            "focusin",
            "Escape",
            "Enter",
        ):
            self.assertIn(token, js)

        with open(os.path.join(REPO_ROOT, "static", "css", "style.css"), "r", encoding="utf-8") as f:
            css = f.read()
        self.assertIn(".glossary-term-tip", css)
        self.assertIn(".glossary-tooltip-popup", css)

        with open(os.path.join(REPO_ROOT, "routes", "__init__.py"), "r", encoding="utf-8") as f:
            init_src = f.read()
        self.assertIn("glossary_tooltip_terms", init_src)

        for name in ("base.html", "index.html", "dashboard.html", "applications.html"):
            with open(os.path.join(REPO_ROOT, "templates", name), "r", encoding="utf-8") as f:
                html = f.read()
            self.assertIn("glossary_tooltips.js", html, f"{name} missing glossary_tooltips.js")


if __name__ == "__main__":
    unittest.main()
