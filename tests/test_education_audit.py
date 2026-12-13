from pathlib import Path
import unittest

from utils.education_audit_service import audit_education_section


REPO_ROOT = Path(__file__).resolve().parent.parent


class EducationAuditTests(unittest.TestCase):
    def test_complete_education_sections_produce_no_warnings_across_grade_formats(self):
        for grade_line in ["CGPA: 8.9/10", "GPA: 3.85/4.0", "Percentage: 89.5%"]:
            resume = f"""
            Education
            B.Tech in Computer Science, Example Institute of Technology | 2026 | {grade_line}
            Relevant Coursework: Data Structures, Algorithms, DBMS, Operating Systems
            """
            res = audit_education_section(resume)
            self.assertEqual(res["status"], "complete", f"Failed for {grade_line}: {res['warnings']}")
            self.assertFalse(res["has_warnings"])
            self.assertEqual(res["warnings"], [])

    def test_missing_entries_are_flagged(self):
        incomplete_resume = """
        Education
        B.Tech in Computer Science
        """
        res = audit_education_section(incomplete_resume)
        self.assertTrue(res["has_warnings"])
        self.assertIn("institution", res["missing_fields"])
        self.assertIn("graduation_year", res["missing_fields"])
        self.assertIn("grade", res["missing_fields"])
        self.assertIn("coursework", res["missing_fields"])

    def test_inconsistent_grade_scales_are_flagged(self):
        mixed_scales_resume = """
        Education
        B.Tech Computer Science, National University | 2026 | CGPA: 8.7/10
        Higher Secondary School, City High School | 2022 | 92%
        Relevant Coursework: Data Structures, DBMS
        """
        res = audit_education_section(mixed_scales_resume)
        self.assertTrue(res["has_inconsistent_scales"])
        self.assertEqual(set(res["scales_found"]), {"cgpa_10", "percentage"})
        self.assertTrue(any("inconsistent grade scales" in w.lower() for w in res["warnings"]))

    def test_oldest_first_education_suggests_most_recent_first(self):
        chronological_resume = """
        Education
        Higher Secondary School, City High School | 2020 | CGPA: 9.2/10
        B.Tech Computer Science, State University | 2024 | CGPA: 8.8/10
        Relevant Coursework: Data Structures, Algorithms
        """
        res = audit_education_section(chronological_resume)
        self.assertFalse(res["reverse_chronological"])
        self.assertTrue(any("most recent education first" in w.lower() for w in res["warnings"]))

    def test_dashboard_and_route_integration(self):
        dashboard = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="educationAuditCard"', dashboard)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/api/resume/education-audit", analysis_py)
        self.assertIn("audit_education_section", analysis_py)


if __name__ == "__main__":
    unittest.main()
