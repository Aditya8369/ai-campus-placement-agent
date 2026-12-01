import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.i18n import (
    DEFAULT_LOCALE,
    LOCALES_DIR,
    LOCALE_NAMES,
    SUPPORTED_LOCALES,
    TRANSLATION_CATALOG,
    get_ai_language_instruction,
    get_all_translations_for_locale,
    get_translation,
)


class TestMultilingualLocales(unittest.TestCase):
    def test_separate_locale_files_exist_for_indian_state_languages(self):
        expected_codes = ("en", "hi", "te", "ta", "kn", "ml", "mr", "bn", "gu", "pa", "or", "es")
        for code in expected_codes:
            locale_file = LOCALES_DIR / f"{code}.json"
            self.assertTrue(locale_file.is_file(), f"Missing separate locale file: {locale_file}")
            self.assertIn(code, SUPPORTED_LOCALES)
            self.assertIn(code, LOCALE_NAMES)
            self.assertIn(code, TRANSLATION_CATALOG)

    def test_switching_language_returns_localized_text_and_falls_back_to_english(self):
        # Hindi, Telugu, Tamil, Marathi, Bengali all return localized app_title
        self.assertNotEqual(get_translation("app_title", "hi"), get_translation("app_title", "en"))
        self.assertNotEqual(get_translation("app_title", "te"), get_translation("app_title", "en"))
        self.assertNotEqual(get_translation("app_title", "ta"), get_translation("app_title", "en"))
        self.assertNotEqual(get_translation("app_title", "mr"), get_translation("app_title", "en"))
        self.assertNotEqual(get_translation("app_title", "bn"), get_translation("app_title", "en"))

        # Key present in en.json but omitted in ta.json falls back to English without errors
        en_val = get_translation("workspace_title", "en")
        ta_fallback = get_translation("workspace_title", "ta")
        self.assertEqual(ta_fallback, en_val)

        # Unknown locale falls back cleanly to English
        self.assertEqual(get_translation("app_title", "xx"), get_translation("app_title", DEFAULT_LOCALE))

        # Merged catalog contains all English keys
        merged_kn = get_all_translations_for_locale("kn")
        self.assertTrue(set(TRANSLATION_CATALOG["en"].keys()).issubset(set(merged_kn.keys())))

    def test_ai_language_instruction_preserves_technical_terms_in_english(self):
        self.assertEqual(get_ai_language_instruction("en"), "")
        for code in ("hi", "te", "ta", "kn", "ml", "mr", "bn", "gu", "pa", "or"):
            inst = get_ai_language_instruction(code)
            self.assertIn(f"({code})", inst)
            self.assertIn("in English", inst)

    def test_non_latin_scripts_serialize_cleanly_in_utf8_json_without_ascii_escaping(self):
        sample_report = {
            "language": "ta",
            "summary": get_translation("hero_heading", "ta"),
            "skills": ["Python", "React", "PostgreSQL"],
        }
        dumped = json.dumps(sample_report, ensure_ascii=False)
        self.assertIn("உதவியுடன்", dumped)
        self.assertNotIn("\\u", dumped)
        reloaded = json.loads(dumped)
        self.assertEqual(reloaded["summary"], sample_report["summary"])


if __name__ == "__main__":
    unittest.main()
