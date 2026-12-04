import json
from pathlib import Path
import tempfile
import unittest

from utils.tech_spelling_service import check_tech_spelling, load_tech_dictionary


REPO_ROOT = Path(__file__).resolve().parent.parent


class TechSpellingTests(unittest.TestCase):
    def test_every_entry_in_data_file_canonical_passes_and_misspellings_flag(self):
        entries = load_tech_dictionary()
        self.assertGreaterEqual(len(entries), 5)

        canonicals = {e["canonical"] for e in entries}
        for required in ("JavaScript", "Node.js", "GitHub", "PostgreSQL", "TypeScript"):
            self.assertIn(required, canonicals)

        for entry in entries:
            canonical = entry["canonical"]
            clean_res = check_tech_spelling(f"Built production services using {canonical}.")
            self.assertEqual(
                clean_res["total_mismatches"],
                0,
                f"Canonical '{canonical}' should not be flagged: {clean_res['mismatches']}",
            )

            for bad in entry["misspellings"]:
                bad_res = check_tech_spelling(f"Skills:\nUsed {bad} in project")
                self.assertGreaterEqual(
                    bad_res["total_mismatches"],
                    1,
                    f"Misspelling '{bad}' for '{canonical}' was not flagged",
                )
                matched = [m for m in bad_res["mismatches"] if m["found"] == bad]
                self.assertEqual(len(matched), 1, f"Expected exact match for '{bad}'")
                self.assertEqual(matched[0]["line"], 2)
                self.assertEqual(matched[0]["suggested"], canonical)

    def test_substrings_inside_other_words_do_not_cause_false_flags(self):
        clean_text = (
            "Skills: JavaScript, TypeScript, GitHub, Node.js, PostgreSQL\n"
            "Portfolio: https://github.com/student/project\n"
        )
        clean_res = check_tech_spelling(clean_text)
        self.assertEqual(clean_res["total_mismatches"], 0)
        self.assertEqual(clean_res["total_inconsistencies"], 0)

        # 'javascript' should flag ONLY JavaScript, NOT 'java'
        js_only = check_tech_spelling("Built UI with javascript")
        self.assertEqual(js_only["total_mismatches"], 1)
        self.assertEqual(js_only["mismatches"][0]["found"], "javascript")
        self.assertEqual(js_only["mismatches"][0]["suggested"], "JavaScript")

    def test_inconsistent_variants_within_one_resume_are_flagged(self):
        resume_text = (
            "Summary: Experienced with JavaScript and Node.js\n"
            "Projects:\n"
            "Built API server with Javascript and node js.\n"
        )
        res = check_tech_spelling(resume_text)
        self.assertEqual(res["total_mismatches"], 2)
        self.assertEqual(res["total_inconsistencies"], 2)

        inconsistent_names = {inc["canonical"] for inc in res["inconsistencies"]}
        self.assertEqual(inconsistent_names, {"JavaScript", "Node.js"})

    def test_custom_data_file_supports_new_names_without_code_changes(self):
        custom_data = {
            "technologies": [
                {"canonical": "Fastify", "misspellings": ["fastify", "FastifyJS"]}
            ]
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            custom_path = Path(tmpdir) / "custom_tech.json"
            custom_path.write_text(json.dumps(custom_data), encoding="utf-8")

            bad = check_tech_spelling("Built API with fastify", data_path=custom_path)
            self.assertEqual(bad["total_mismatches"], 1)
            self.assertEqual(bad["mismatches"][0]["suggested"], "Fastify")

            good = check_tech_spelling("Built API with Fastify", data_path=custom_path)
            self.assertEqual(good["total_mismatches"], 0)

    def test_dashboard_and_routes_integrate_tech_spelling(self):
        dashboard = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="techSpellingCard"', dashboard)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/api/resume/tech-spelling", analysis_py)
        self.assertIn("check_tech_spelling", analysis_py)


if __name__ == "__main__":
    unittest.main()
