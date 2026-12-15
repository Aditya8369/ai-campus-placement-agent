import json
import logging
import unittest

from utils.header_contact_checker import check_header_contacts, extract_header_text
from utils.resume_fact_checker import run_resume_fact_check


class _CaptureAllLogsHandler(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.DEBUG)
        self.messages = []

    def emit(self, record):
        self.messages.append(self.format(record))


class HeaderContactCheckerIssue1794Tests(unittest.TestCase):
    def test_valid_header_contacts_and_profile_links_pass(self):
        resume = """
        Ananya Sharma
        Bengaluru, India | ananya.sharma@example.com | +91 98765 43210
        https://www.linkedin.com/in/ananya-sharma | https://github.com/ananyasharma

        SUMMARY
        Final-year CS student specializing in Python and distributed backend services.
        """
        res = check_header_contacts(resume)
        self.assertTrue(res["all_valid"])
        self.assertFalse(res["has_issues"])
        self.assertEqual(res["issues"], [])
        self.assertTrue(res["local_only"])
        self.assertEqual(res["network_calls_made"], 0)
        for field in ("email", "phone", "linkedin", "github"):
            self.assertEqual(res["checks"][field]["status"], "valid")
            self.assertTrue(res["checks"][field]["present"])
            self.assertTrue(res["checks"][field]["valid"])

    def test_missing_items_and_links_outside_header_flagged_with_fixes(self):
        # Contacts buried in bottom Projects section should NOT count as header contacts
        resume = """
        Rohan Verma
        Bengaluru 560001 | Class of 2020 - 2024

        PROJECTS
        Built CLI tool — contact me at rohan@example.com or https://github.com/rohanverma
        """
        header = extract_header_text(resume)
        self.assertNotIn("rohan@example.com", header)

        res = check_header_contacts(resume)
        self.assertTrue(res["has_issues"])
        self.assertFalse(res["all_valid"])
        self.assertEqual(len(res["missing_items"]), 4)
        self.assertEqual(len(res["malformed_items"]), 0)
        for item in res["missing_items"]:
            self.assertEqual(item["status"], "missing")
            self.assertTrue(item["fix"])

    def test_malformed_email_phone_linkedin_and_github_flagged_with_fixes(self):
        resume = """
        Alex Rivera
        Email: alex@gmail | Phone: 12345abc
        LinkedIn: https://linkedin.com/in/ | GitHub: htp://github.com/alexrivera

        EXPERIENCE
        Intern at DemoCorp
        """
        res = check_header_contacts(resume)
        self.assertTrue(res["has_issues"])
        self.assertFalse(res["all_valid"])
        self.assertEqual(len(res["malformed_items"]), 4)
        for field in ("email", "phone", "linkedin", "github"):
            chk = res["checks"][field]
            self.assertEqual(chk["status"], "malformed")
            self.assertTrue(chk["present"])
            self.assertFalse(chk["valid"])
            self.assertTrue(chk["fix"])

        # Also test bare domain & short numeric phone & invalid scheme
        res2 = check_header_contacts(
            "Patel | patel..k@domain.com | +91 9876 | linkedin.con/in/patel | https://github.com/"
        )
        for field in ("email", "phone", "linkedin", "github"):
            self.assertEqual(res2["checks"][field]["status"], "malformed")

    def test_personal_data_checked_locally_and_never_logged(self):
        secret_email = "private.student99@campus.edu"
        secret_phone = "+91 9988776655"
        secret_li = "https://www.linkedin.com/in/private-student-99"
        secret_gh = "https://github.com/privatestudent99"
        resume = f"Jane Doe\n{secret_email} | {secret_phone}\n{secret_li} | {secret_gh}\n"

        root_logger = logging.getLogger()
        handler = _CaptureAllLogsHandler()
        orig_level = root_logger.level
        root_logger.setLevel(logging.DEBUG)
        root_logger.addHandler(handler)
        try:
            res = check_header_contacts(resume)
        finally:
            root_logger.removeHandler(handler)
            root_logger.setLevel(orig_level)

        self.assertEqual(handler.messages, [])
        serialized = json.dumps(res)
        for pii in (secret_email, secret_phone, secret_li, secret_gh):
            self.assertNotIn(pii, serialized)

    def test_integration_with_resume_fact_checker(self):
        report = run_resume_fact_check("Jane Doe\njane@example.com\nEXPERIENCE\nIntern (2023 - Present)")
        self.assertIn("header_contact_check", report)
        hcc = report["header_contact_check"]
        self.assertEqual(hcc["checks"]["email"]["status"], "valid")
        self.assertEqual(hcc["checks"]["phone"]["status"], "missing")
        self.assertEqual(hcc["checks"]["linkedin"]["status"], "missing")
        self.assertEqual(hcc["checks"]["github"]["status"], "missing")


if __name__ == "__main__":
    unittest.main()
