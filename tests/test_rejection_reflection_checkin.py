"""
Unit tests for the optional Constructive Rejection Check-In & Support Contacts:
- Support contacts and disclaimer load from data/campus_support_contacts.json
- Local-only practice recommendation mapping (no external network/AI calls)
- Check-in is optional & skippable; template sends no reflection text externally
- Route and UI button triggers exist
"""

import os
import unittest

from utils.rejection_reflection_service import (
    DEFAULT_SUPPORT_CONFIG_PATH,
    load_support_contacts,
    recommend_practice_links,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestRejectionReflectionCheckin(unittest.TestCase):
    def test_support_contacts_and_disclaimer_come_from_config_file(self):
        self.assertTrue(os.path.exists(DEFAULT_SUPPORT_CONFIG_PATH))
        info = load_support_contacts()
        self.assertIn("not a substitute for professional", info["disclaimer"].lower())
        self.assertGreaterEqual(len(info["contacts"]), 2)
        for contact in info["contacts"]:
            self.assertTrue(contact.get("name"))
            self.assertTrue(contact.get("email") or contact.get("phone"))

    def test_practice_links_match_answers_locally(self):
        dsa_recs = recommend_practice_links(
            went_well="Good intro",
            to_improve="Struggled with DSA graph algorithms",
            next_step="Practice 2 coding problems",
        )
        urls = [r["url"] for r in dsa_recs]
        self.assertIn("/coding-practice", urls)

        hr_recs = recommend_practice_links(
            to_improve="Felt nervous in HR behavioral questions",
            next_step="Review HR intro",
        )
        self.assertIn("/interview/hr-answer-bank", [r["url"] for r in hr_recs])

        fallback_recs = recommend_practice_links("", "", "")
        self.assertGreaterEqual(len(fallback_recs), 2)

    def test_template_is_skippable_and_sends_no_text_externally(self):
        with open(os.path.join(REPO_ROOT, "templates", "rejection_checkin.html"), "r", encoding="utf-8") as f:
            tmpl = f.read()

        for token in (
            "btnSkipCheckin",
            "wentWellInput",
            "toImproveInput",
            "nextStepInput",
            "professionalSupportDisclaimer",
            "campusSupportContacts",
            "recommendedPracticeList",
        ):
            self.assertIn(token, tmpl)

        # Ensure client-side reflection script makes zero fetch/XHR calls
        self.assertNotIn("fetch(", tmpl)
        self.assertNotIn("XMLHttpRequest", tmpl)

    def test_route_and_ui_buttons_exist(self):
        with open(os.path.join(REPO_ROOT, "routes", "tracker.py"), "r", encoding="utf-8") as f:
            tracker_src = f.read()
        self.assertIn("/rejection-checkin", tracker_src)

        with open(os.path.join(REPO_ROOT, "templates", "applications.html"), "r", encoding="utf-8") as f:
            apps_html = f.read()
        self.assertIn("/rejection-checkin", apps_html)
        self.assertIn("btnStartRejectionCheckin", apps_html)

        with open(os.path.join(REPO_ROOT, "templates", "index.html"), "r", encoding="utf-8") as f:
            index_html = f.read()
        self.assertIn("/rejection-checkin", index_html)


if __name__ == "__main__":
    unittest.main()
