import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.mentor_share_anonymizer import (
    MENTOR_PLACEHOLDERS,
    MENTOR_SHARE_WARNING,
    anonymize_for_mentor_share,
    apply_mentor_replacements,
    detect_mentor_share_items,
    export_mentor_share_copy,
)
from utils.pii_redactor import redact_pii as ai_redact_pii


SAMPLE_RESUME = """Aarav Sharma
Email: aarav.sharma@example.com | Phone: +91 98765 43210
Address: 42 MG Road, Indiranagar, Bengaluru 560038
LinkedIn: https://linkedin.com/in/aarav-sharma | GitHub: https://github.com/aaravsharma
Portfolio: leetcode.com/u/aarav_s

EDUCATION
B.Tech in Computer Science, NIT Surathkal (2022 - 2026)

EXPERIENCE
Software Engineering Intern, Acme Tech (May 2025 - Jul 2025)
- Built REST APIs in Python and Flask, reducing latency by 30%.
- Aarav Sharma received the Best Intern Award.
"""


class TestMentorShareAnonymizer(unittest.TestCase):
    def test_detects_all_personal_detail_categories(self):
        items = detect_mentor_share_items(SAMPLE_RESUME)
        categories = {item["category"] for item in items}

        self.assertIn("name", categories)
        self.assertIn("email", categories)
        self.assertIn("phone", categories)
        self.assertIn("address", categories)
        self.assertIn("profile_link", categories)

        originals = {item["original"] for item in items}
        self.assertIn("Aarav Sharma", originals)
        self.assertIn("aarav.sharma@example.com", originals)
        self.assertIn("+91 98765 43210", originals)
        self.assertIn("42 MG Road, Indiranagar, Bengaluru 560038", originals)
        self.assertIn("https://linkedin.com/in/aarav-sharma", originals)
        self.assertIn("https://github.com/aaravsharma", originals)
        self.assertIn("leetcode.com/u/aarav_s", originals)

    def test_anonymize_replaces_known_details_and_includes_warning(self):
        result = anonymize_for_mentor_share(SAMPLE_RESUME)

        self.assertTrue(result["success"])
        self.assertEqual(result["warning"], MENTOR_SHARE_WARNING)
        self.assertIn("miss", result["warning"].lower())

        anon = result["anonymized_text"]
        self.assertNotIn("Aarav Sharma", anon)
        self.assertNotIn("aarav.sharma@example.com", anon)
        self.assertNotIn("98765 43210", anon)
        self.assertNotIn("42 MG Road", anon)
        self.assertNotIn("linkedin.com/in/aarav-sharma", anon)
        self.assertNotIn("github.com/aaravsharma", anon)
        self.assertNotIn("leetcode.com/u/aarav_s", anon)

        self.assertIn(MENTOR_PLACEHOLDERS["name"], anon)
        self.assertIn(MENTOR_PLACEHOLDERS["email"], anon)
        self.assertIn(MENTOR_PLACEHOLDERS["phone"], anon)
        self.assertIn(MENTOR_PLACEHOLDERS["address"], anon)
        self.assertIn(MENTOR_PLACEHOLDERS["profile_link"], anon)

        # Resume content remains intact
        self.assertIn("NIT Surathkal", anon)
        self.assertIn("Built REST APIs in Python and Flask", anon)

    def test_student_can_edit_placeholders_and_toggle_replacements(self):
        detected = anonymize_for_mentor_share(SAMPLE_RESUME)
        replacements = detected["replacements"]

        # Edit name placeholder and disable GitHub link replacement
        for item in replacements:
            if item["category"] == "name":
                item["placeholder"] = "[CANDIDATE_A]"
            if "github.com" in item["original"]:
                item["enabled"] = False

        updated = apply_mentor_replacements(SAMPLE_RESUME, replacements)
        anon = updated["anonymized_text"]

        self.assertIn("[CANDIDATE_A]", anon)
        self.assertNotIn("Aarav Sharma", anon)
        self.assertIn("https://github.com/aaravsharma", anon)
        self.assertNotIn("https://linkedin.com/in/aarav-sharma", anon)

    def test_export_text_and_markdown(self):
        detected = anonymize_for_mentor_share(SAMPLE_RESUME)
        anon = detected["anonymized_text"]

        txt_export = export_mentor_share_copy(anon, export_format="txt")
        self.assertEqual(txt_export["format"], "txt")
        self.assertEqual(txt_export["extension"], "txt")
        self.assertEqual(txt_export["filename"], "Resume_Mentor_Review.txt")
        self.assertIn(MENTOR_PLACEHOLDERS["email"], txt_export["content"])
        self.assertEqual(txt_export["warning"], MENTOR_SHARE_WARNING)

        md_export = export_mentor_share_copy(anon, export_format="markdown", include_header_note=True)
        self.assertEqual(md_export["format"], "md")
        self.assertEqual(md_export["extension"], "md")
        self.assertEqual(md_export["filename"], "Resume_Mentor_Review.md")
        self.assertTrue(md_export["content"].startswith("<!-- Anonymized resume copy"))

    def test_separate_from_ai_pii_redactor(self):
        # AI redactor intentionally keeps candidate name untouched unless configured,
        # whereas mentor-share anonymizer detects and replaces the name too.
        ai_redacted = ai_redact_pii(SAMPLE_RESUME, enabled=True)
        mentor_redacted = anonymize_for_mentor_share(SAMPLE_RESUME)["anonymized_text"]

        self.assertIn("Aarav Sharma", ai_redacted)
        self.assertNotIn("Aarav Sharma", mentor_redacted)


if __name__ == "__main__":
    unittest.main()
