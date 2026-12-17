"""Tests for Issue #1948: outdated and space-wasting resume section detection."""

import unittest
from pathlib import Path

from utils.outdated_resume_sections import detect_outdated_resume_sections


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestOutdatedResumeSections(unittest.TestCase):
    def test_empty_resume_returns_no_findings(self):
        result = detect_outdated_resume_sections("")
        self.assertFalse(result["has_findings"])
        self.assertEqual(result["finding_count"], 0)
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["estimated_lines_saved"], 0)
        self.assertEqual(result["summary_message"], "")

    def test_detects_declaration_with_heading_and_signoff(self):
        resume = (
            "Aarav Sharma\n"
            "B.Tech Computer Science\n\n"
            "DECLARATION\n"
            "I hereby declare that the above information is true to the best of my knowledge.\n"
            "Place: Bengaluru\n"
            "Date: 15-05-2026\n"
            "Signature: Aarav Sharma\n"
        )
        result = detect_outdated_resume_sections(resume)
        self.assertTrue(result["has_findings"])
        self.assertEqual(result["finding_count"], 1)
        finding = result["findings"][0]
        self.assertEqual(finding["type"], "declaration")
        self.assertEqual(finding["estimated_lines_saved"], 5)
        self.assertEqual(result["estimated_lines_saved"], 5)
        self.assertIn("declaration", finding["explanation"].lower())
        self.assertIn("frees up space", finding["explanation"].lower())
        self.assertIn("5 lines", result["summary_message"])

    def test_detects_oversized_multiline_hobbies_section(self):
        resume = (
            "Priya Nair\n"
            "SKILLS\n"
            "Python, Flask, SQL\n\n"
            "HOBBIES & INTERESTS\n"
            "- Playing Cricket and Badminton\n"
            "- Listening to Classical and Pop Music\n"
            "- Watching Documentaries and Sci-Fi Movies\n"
            "- Reading Fiction Novels and Comics\n"
            "- Travelling and Street Photography\n\n"
            "EDUCATION\n"
            "B.E. Information Science\n"
        )
        result = detect_outdated_resume_sections(resume)
        self.assertTrue(result["has_findings"])
        types = [f["type"] for f in result["findings"]]
        self.assertEqual(types, ["oversized_hobbies"])
        finding = result["findings"][0]
        self.assertGreaterEqual(finding["estimated_lines_saved"], 6)
        self.assertEqual(result["estimated_lines_saved"], finding["estimated_lines_saved"])
        self.assertIn("hobbies", finding["explanation"].lower())

    def test_detects_oversized_inline_hobbies_list(self):
        resume = (
            "Rohan Verma\n"
            "PROJECTS\n"
            "Built inventory REST service.\n"
            "Hobbies: Cricket, Football, Badminton, Table Tennis, Chess, Cooking, Photography, Travelling\n"
        )
        result = detect_outdated_resume_sections(resume)
        self.assertTrue(result["has_findings"])
        self.assertEqual([f["type"] for f in result["findings"]], ["oversized_hobbies"])
        self.assertGreaterEqual(result["estimated_lines_saved"], 2)

    def test_detects_references_available_on_request(self):
        resume = (
            "Neha Kulkarni\n"
            "EXPERIENCE\n"
            "Software Engineering Intern, Acme Corp\n\n"
            "References:\n"
            "Available upon request.\n"
        )
        result = detect_outdated_resume_sections(resume)
        self.assertTrue(result["has_findings"])
        finding = result["findings"][0]
        self.assertEqual(finding["type"], "references_on_request")
        self.assertEqual(finding["estimated_lines_saved"], 2)
        self.assertIn("references", finding["explanation"].lower())

        inline_resume = (
            "Neha Kulkarni\n"
            "References will be furnished on request.\n"
        )
        inline_result = detect_outdated_resume_sections(inline_resume)
        self.assertTrue(inline_result["has_findings"])
        self.assertEqual(inline_result["findings"][0]["type"], "references_on_request")
        self.assertEqual(inline_result["estimated_lines_saved"], 1)

    def test_detects_all_three_sections_together_and_sums_lines(self):
        resume = (
            "Siddharth Rao\n"
            "HOBBIES\n"
            "- Swimming\n"
            "- Gardening\n"
            "- Philately\n"
            "- Trekking\n\n"
            "REFERENCES\n"
            "References available on request.\n\n"
            "Declaration:\n"
            "I solemnly declare that all details furnished above are true to the best of my knowledge.\n"
            "Place: Pune\n"
        )
        result = detect_outdated_resume_sections(resume)
        self.assertTrue(result["has_findings"])
        found_types = {f["type"] for f in result["findings"]}
        self.assertEqual(found_types, {"oversized_hobbies", "references_on_request", "declaration"})
        expected_total = sum(f["estimated_lines_saved"] for f in result["findings"])
        self.assertEqual(result["estimated_lines_saved"], expected_total)
        self.assertGreaterEqual(expected_total, 10)
        self.assertIn(f"{expected_total} lines", result["summary_message"])

    def test_clean_technical_resume_has_zero_false_positives(self):
        clean_resume = (
            "Ananya Sen\n"
            "ananya.sen@example.com | github.com/ananyasen\n\n"
            "SUMMARY\n"
            "Final-year CS student focused on distributed backend systems and clean API design.\n\n"
            "EXPERIENCE\n"
            "Backend Intern | FinStack (May 2025 - Aug 2025)\n"
            "- Authored OpenAPI specification and declared typed schemas for 14 endpoints.\n"
            "- Published developer API reference docs and cross-referenced audit logs in PostgreSQL.\n\n"
            "RESEARCH INTERESTS\n"
            "Distributed consensus, database internals, query optimization.\n\n"
            "Interests: Chess, Distance Running\n"
        )
        result = detect_outdated_resume_sections(clean_resume)
        self.assertFalse(result["has_findings"])
        self.assertEqual(result["finding_count"], 0)
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["estimated_lines_saved"], 0)
        self.assertEqual(result["summary_message"], "")

    def test_app_routes_pipeline_coordinator_and_dashboard_wiring(self):
        routes_src = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        async_src = (REPO_ROOT / "utils" / "async_pipeline.py").read_text(encoding="utf-8")
        coord_src = (REPO_ROOT / "agents" / "coordinator.py").read_text(encoding="utf-8")
        tpl_src = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")

        self.assertIn("detect_outdated_resume_sections", routes_src)
        self.assertIn("outdated_sections_audit=outdated_sections_audit", routes_src)
        self.assertIn("detect_outdated_resume_sections", async_src)
        self.assertIn("outdated_sections_audit", async_src)
        self.assertIn("detect_outdated_resume_sections", coord_src)
        self.assertIn("outdatedSectionsCard", tpl_src)
        self.assertIn("estimated_lines_saved", tpl_src)


if __name__ == "__main__":
    unittest.main()
