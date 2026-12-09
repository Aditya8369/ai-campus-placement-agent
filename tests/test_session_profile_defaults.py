"""
Unit tests for the optional session-only student profile defaults questionnaire:
- Answers stored strictly in the session dict (not persisted outside session)
- Skipping the questionnaire sets skipped=True and does not block anything
- Context processor, settings routes, career preferences prefill, and templates
"""

import os
import unittest

from utils.session_profile_defaults import (
    clear_session_defaults,
    get_session_defaults,
    is_questionnaire_pending,
    save_session_defaults,
    skip_session_questionnaire,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestSessionProfileDefaults(unittest.TestCase):
    def test_answers_stored_in_session_only(self):
        session_a = {}
        session_b = {}

        self.assertTrue(is_questionnaire_pending(session_a))

        saved = save_session_defaults(
            session_a,
            {
                "branch": "CSE",
                "graduation_year": "2027",
                "target_roles": "Backend Engineer, SDE-1",
                "preferred_locations": "Bengaluru, Remote",
                "goals": "Crack product-based SDE role",
            },
        )
        self.assertEqual(saved["branch"], "CSE")
        self.assertEqual(saved["graduation_year"], 2027)
        self.assertEqual(saved["target_roles"], ["Backend Engineer", "SDE-1"])
        self.assertEqual(saved["preferred_locations"], ["Bengaluru", "Remote"])
        self.assertEqual(saved["goals"], "Crack product-based SDE role")
        self.assertFalse(is_questionnaire_pending(session_a))

        # Separate session remains completely unaffected (no DB/file persistence)
        self.assertEqual(get_session_defaults(session_b)["branch"], "")
        self.assertTrue(is_questionnaire_pending(session_b))

        # Clearing removes from session
        cleared = clear_session_defaults(session_a)
        self.assertEqual(cleared["branch"], "")
        self.assertTrue(is_questionnaire_pending(session_a))

    def test_skipping_questionnaire_does_not_block_and_persists_in_session(self):
        session_store = {}
        self.assertTrue(is_questionnaire_pending(session_store))
        skipped = skip_session_questionnaire(session_store)
        self.assertTrue(skipped["skipped"])
        self.assertFalse(is_questionnaire_pending(session_store))

        # Can still edit later in settings
        updated = save_session_defaults(session_store, {"branch": "IT", "graduation_year": 2026})
        self.assertEqual(updated["branch"], "IT")
        self.assertFalse(updated["skipped"])

    def test_routes_context_and_templates_wired(self):
        with open(os.path.join(REPO_ROOT, "routes", "__init__.py"), "r", encoding="utf-8") as f:
            init_src = f.read()
        self.assertIn("session_profile_defaults", init_src)
        self.assertIn("show_onboarding_questionnaire", init_src)

        with open(os.path.join(REPO_ROOT, "routes", "auth.py"), "r", encoding="utf-8") as f:
            auth_src = f.read()
        for route in (
            "/settings/profile-defaults",
            "/api/session/profile-defaults",
            "/api/session/profile-defaults/skip",
        ):
            self.assertIn(route, auth_src)

        with open(os.path.join(REPO_ROOT, "routes", "jobs.py"), "r", encoding="utf-8") as f:
            jobs_src = f.read()
        self.assertIn("get_session_defaults", jobs_src)

        with open(os.path.join(REPO_ROOT, "templates", "profile_defaults_settings.html"), "r", encoding="utf-8") as f:
            settings_html = f.read()
        self.assertIn("profileDefaultsSettingsForm", settings_html)

        with open(os.path.join(REPO_ROOT, "templates", "index.html"), "r", encoding="utf-8") as f:
            index_html = f.read()
        self.assertIn("sessionOnboardingCard", index_html)
        self.assertIn("btnSkipOnboarding", index_html)
        self.assertIn("/settings/profile-defaults", index_html)


if __name__ == "__main__":
    unittest.main()
