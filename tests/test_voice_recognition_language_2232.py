"""Tests for Issue #2232: Voice Recognition Input Language Selector & Persistence."""

import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestVoiceRecognitionLanguage2232(unittest.TestCase):
    def test_language_catalog_json_and_js_stay_in_sync_with_en_us_default(self):
        catalog_path = REPO_ROOT / "data" / "voice_recognition_languages.json"
        self.assertTrue(catalog_path.is_file(), "Missing data/voice_recognition_languages.json")
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))

        self.assertEqual(catalog.get("default_language"), "en-US")
        languages = catalog.get("languages") or []
        self.assertGreaterEqual(len(languages), 8)
        codes = [entry["code"] for entry in languages]
        self.assertEqual(codes[0], "en-US", "Default en-US must be first to keep default behavior")
        for required_code in ("en-US", "en-IN", "hi-IN"):
            self.assertIn(required_code, codes)
        for entry in languages:
            self.assertRegex(entry["code"], r"^[a-z]{2}-[A-Z]{2}$")
            self.assertTrue(entry.get("label"))

        helper_js = (REPO_ROOT / "static" / "js" / "voice_recognition_language.js").read_text(
            encoding="utf-8"
        )
        self.assertIn('const DEFAULT_VOICE_LANG = "en-US";', helper_js)
        self.assertIn('const VOICE_LANG_STORAGE_KEY = "interview_voice_recognition_lang_v1";', helper_js)
        for entry in languages:
            self.assertIn(f'code: "{entry["code"]}"', helper_js)

    def test_helper_implements_persistence_unsupported_disabling_and_fallback(self):
        helper_js = (REPO_ROOT / "static" / "js" / "voice_recognition_language.js").read_text(
            encoding="utf-8"
        )
        # Persistence across sessions via localStorage
        self.assertIn("localStorage.getItem(key)", helper_js)
        self.assertIn("localStorage.setItem(key, value)", helper_js)
        # Browser capability detection & async SpeechRecognition.available() support
        self.assertIn("SpeechRec.supportedLanguages", helper_js)
        self.assertIn("SpeechRec.available", helper_js)
        # Disables unsupported options with clear explanation
        self.assertIn("opt.disabled = true;", helper_js)
        self.assertIn("Unsupported in this browser", helper_js)
        self.assertIn("Voice recognition is not supported by this browser", helper_js)
        self.assertIn("handleLanguageNotSupportedError", helper_js)
        # Prevents duplicate listener attachment on repeated sync calls
        self.assertIn("voiceLangBound", helper_js)

    def test_interview_templates_and_scripts_wire_voice_language_without_altering_feedback_lang(self):
        interview_html = (REPO_ROOT / "templates" / "interview.html").read_text(encoding="utf-8")
        self.assertIn('id="voiceRecognitionLangSelect"', interview_html)
        self.assertIn('id="voiceRecognitionLangNotice"', interview_html)
        self.assertIn('option value="en-US" selected', interview_html)
        self.assertIn("js/voice_recognition_language.js", interview_html)
        self.assertIn("feedback language unchanged", interview_html)
        self.assertIn('event.error === "language-not-supported"', interview_html)

        component_html = (REPO_ROOT / "templates" / "voice_recording_component.html").read_text(
            encoding="utf-8"
        )
        self.assertIn('id="voiceComponentLangSelect"', component_html)
        self.assertIn('id="voiceComponentLangNotice"', component_html)
        self.assertIn("js/voice_recognition_language.js", component_html)
        self.assertIn("err.error === 'language-not-supported'", component_html)

        for js_rel in ("static/js/modules/interview.js", "static/js/script.js"):
            js_text = (REPO_ROOT / js_rel).read_text(encoding="utf-8")
            self.assertIn("resolveVoiceRecognitionLang", js_text, f"Missing resolver in {js_rel}")
            self.assertIn(
                "recognition.lang = resolveVoiceRecognitionLang();",
                js_text,
                f"Next recording must refresh recognition.lang in {js_rel}",
            )
            self.assertIn(
                'event.error === "language-not-supported"',
                js_text,
                f"Missing language-not-supported handler in {js_rel}",
            )
            self.assertIn(
                "handleLanguageNotSupportedError",
                js_text,
                f"Missing unsupported language helper call in {js_rel}",
            )

        # Feedback language handling in routes/interview.py stays untouched
        interview_py = (REPO_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        self.assertIn("output_language", interview_py)


if __name__ == "__main__":
    unittest.main()
