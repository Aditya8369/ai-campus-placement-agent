from pathlib import Path
import unittest
from unittest.mock import patch

from utils.contact_audit_service import audit_contact_details


REPO_ROOT = Path(__file__).resolve().parent.parent


class ContactAuditTests(unittest.TestCase):
    def test_valid_details_produce_no_warnings_and_make_no_network_calls(self):
        valid_resume = """
        Priya Sharma
        priya.sharma@example.edu | +91 9876543210 | https://www.linkedin.com/in/priya-sharma | https://github.com/priya-sharma
        """
        with patch("urllib.request.urlopen", side_effect=AssertionError("Network call not allowed")):
            with patch("socket.create_connection", side_effect=AssertionError("Socket call not allowed")):
                res = audit_contact_details(valid_resume)

        self.assertEqual(res["status"], "valid")
        self.assertFalse(res["has_warnings"])
        self.assertEqual(res["warnings"], [])
        self.assertEqual(res["network_requests_made"], 0)
        for key in ("email", "phone", "linkedin", "github"):
            self.assertTrue(res["checks"][key]["present"])
            self.assertTrue(res["checks"][key]["valid"])

    def test_malformed_contact_details_are_flagged(self):
        malformed_resume = """
        Alex Student
        Email: alex@nodot | Phone: 12345
        LinkedIn: linkedin.com/alex-student
        GitHub: github.com/
        """
        res = audit_contact_details(malformed_resume)
        self.assertTrue(res["has_warnings"])
        self.assertFalse(res["checks"]["email"]["valid"])
        self.assertFalse(res["checks"]["phone"]["valid"])
        self.assertFalse(res["checks"]["linkedin"]["valid"])
        self.assertFalse(res["checks"]["github"]["valid"])

    def test_unprofessional_email_and_placeholders_are_flagged(self):
        unprof_resume = """
        Alex Student
        coolboy69@gmail.com | +91 9876543210 | linkedin.com/in/alex-student | github.com/alexstudent
        """
        res_unprof = audit_contact_details(unprof_resume)
        self.assertTrue(res_unprof["has_warnings"])
        self.assertTrue(res_unprof["checks"]["email"].get("unprofessional"))

        placeholder_resume = """
        [Your Name]
        [Your Email] | 123-456-7890 | linkedin.com/in/your-name | github.com/username
        """
        res_ph = audit_contact_details(placeholder_resume)
        self.assertTrue(res_ph["has_warnings"])
        joined = " ".join(res_ph["warnings"]).lower()
        self.assertIn("placeholder", joined)

    def test_dashboard_and_route_integration(self):
        dashboard = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="contactAuditCard"', dashboard)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/api/resume/contact-audit", analysis_py)
        self.assertIn("audit_contact_details", analysis_py)


if __name__ == "__main__":
    unittest.main()
