"""Tests for utils.privacy_settings_store."""

import unittest

from utils.privacy_settings_store import update_privacy_settings


class TestPrivacySettingsStore(unittest.TestCase):
    """Unit tests for privacy settings management."""

    def test_updates_only_known_boolean_privacy_flags(self):
        updated = update_privacy_settings(
            {"save_resume_text": True},
            {"save_ai_history": False, "unknown_flag": True},
        )
        self.assertTrue(updated["save_resume_text"])
        self.assertFalse(updated["save_ai_history"])
        self.assertNotIn("unknown_flag", updated)


if __name__ == "__main__":
    unittest.main()
