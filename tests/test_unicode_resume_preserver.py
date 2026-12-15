"""Tests for utils.unicode_resume_preserver."""

import json
import unittest

from utils.unicode_resume_preserver import (
    UnicodePreservationReport,
    analyze_unicode_preservation,
    decode_bytes_preserving_unicode,
    detect_unicode_scripts,
    normalize_resume_text_unicode,
    repair_common_mojibake,
    safe_unicode_json_dumps,
)


class TestUnicodeResumePreserver(unittest.TestCase):
    """Unit tests for Unicode-safe resume text extraction and normalization."""

    def test_preserves_accented_latin_and_non_latin_scripts(self):
        resume = "Name: José García\nUniversity: École Polytechnique\nSkills: Python, 日本語, हिन्दी"
        normalized = normalize_resume_text_unicode(resume)
        self.assertIn("José García", normalized)
        self.assertIn("École Polytechnique", normalized)
        self.assertIn("日本語", normalized)
        self.assertIn("हिन्दी", normalized)

    def test_nfc_normalization_combines_decomposed_accents(self):
        decomposed = "re\u0301sume\u0301"
        normalized = normalize_resume_text_unicode(decomposed)
        self.assertEqual(normalized, "résumé")

    def test_removes_control_and_zero_width_characters(self):
        dirty = "Python\x00\x07\u200b Developer\ufeff"
        normalized = normalize_resume_text_unicode(dirty)
        self.assertEqual(normalized, "Python Developer")

    def test_repairs_common_mojibake(self):
        broken = "JosÃ©â€™s rÃ©sumÃ© â€“ Senior Engineer"
        repaired = repair_common_mojibake(broken)
        self.assertEqual(repaired, "José's résumé – Senior Engineer")

    def test_decode_bytes_preserving_unicode_handles_utf8_and_bom(self):
        raw = "résumé — भारत".encode("utf-8-sig")
        decoded = decode_bytes_preserving_unicode(raw)
        self.assertEqual(decoded, "résumé — भारत")

    def test_decode_empty_bytes_returns_empty_string(self):
        self.assertEqual(decode_bytes_preserving_unicode(b""), "")

    def test_detect_unicode_scripts_identifies_multiple_scripts(self):
        scripts = detect_unicode_scripts("José García | हिन्दी | 東京")
        self.assertIn("Latin", scripts)
        self.assertIn("Devanagari", scripts)
        self.assertIn("CJK", scripts)

    def test_analyze_unicode_preservation_reports_counts_and_scripts(self):
        raw = "JosÃ©\u200b\nSkills: Python, हिन्दी"
        report = analyze_unicode_preservation(raw)
        self.assertIsInstance(report, UnicodePreservationReport)
        self.assertEqual(report.mojibake_fixed, 1)
        self.assertEqual(report.control_chars_removed, 1)
        self.assertGreater(report.non_ascii_count, 0)
        self.assertIn("Devanagari", report.detected_scripts)
        data = report.to_dict()
        self.assertEqual(data["mojibake_fixed"], 1)

    def test_safe_unicode_json_dumps_keeps_unicode_un_escaped(self):
        dumped = safe_unicode_json_dumps({"name": "José", "city": "東京"})
        self.assertIn("José", dumped)
        self.assertIn("東京", dumped)
        self.assertEqual(json.loads(dumped)["name"], "José")


if __name__ == "__main__":
    unittest.main()
