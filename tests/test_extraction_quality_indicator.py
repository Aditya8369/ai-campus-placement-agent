"""
Tests for File Extraction Quality Indicators (Issue #798)
=========================================================
Validates word count sufficiency, non-printable symbol ratio calculation,
run-on word detection, section header recognition, scoring, and API response.
"""

import unittest
from app import create_app
from utils.extraction_quality_indicator import (
    assess_extraction_quality,
    STANDARD_SECTION_PATTERNS,
)


class TestExtractionQualityIndicator(unittest.TestCase):
    """Test suite for file extraction quality indicators."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_empty_or_whitespace_text(self):
        """Empty text returns 0 quality score and Unusable tier."""
        res = assess_extraction_quality("")
        self.assertEqual(res["quality_score"], 0)
        self.assertEqual(res["quality_tier"], "Unreadable")
        self.assertFalse(res["is_usable"])
        self.assertGreater(len(res["warnings"]), 0)

    def test_high_quality_clean_resume(self):
        """Clean structured resume achieves high quality score."""
        clean_text = """
        John Doe - Software Engineer
        Education:
        B.Tech in Computer Science, 2024.
        Technical Skills:
        Python, JavaScript, React, Docker, SQL, Git, Linux, Flask.
        Work Experience:
        Software Engineering Intern at CloudWorks. Designed RESTful microservices.
        Projects:
        AI Campus Placement Agent - Full stack Flask and Jinja application.
        Certifications:
        AWS Certified Cloud Practitioner, 2023.
        """ * 3  # Sufficient word count

        res = assess_extraction_quality(clean_text, filename="resume.pdf")
        self.assertGreaterEqual(res["quality_score"], 80)
        self.assertEqual(res["quality_tier"], "Excellent")
        self.assertTrue(res["is_usable"])
        self.assertGreaterEqual(len(res["recognized_sections"]), 4)

    def test_garbled_or_corrupted_symbol_noise(self):
        """Flags high ratio of unprintable symbols from corrupted PDF fonts."""
        bad_text = "John \u2605\u2606\ufffd\ufffd Doe \u0000\u0001\u0002" * 50
        res = assess_extraction_quality(bad_text)
        self.assertLess(res["quality_score"], 60)
        self.assertGreater(res["metrics"]["symbol_ratio"], 0.05)
        self.assertTrue(any("unrecognized symbols" in w for w in res["warnings"]))

    def test_run_on_words_detection(self):
        """Flags merged run-on text with excessive average word length."""
        runon_text = "ExperiencedSoftwareEngineerSpecializedInCloudDeploymentsAndMicroserviceArchitecture " * 20
        res = assess_extraction_quality(runon_text)
        self.assertGreater(res["metrics"]["avg_word_length"], 15.0)
        self.assertTrue(any("average word length" in w for w in res["warnings"]))

    def test_api_extraction_quality_endpoint(self):
        """POST /api/analysis/extraction-quality returns diagnostic JSON."""
        payload = {
            "text": "Education: B.Tech. Experience: Developer. Skills: Python, React. Projects: Web App.",
            "filename": "sample.pdf",
        }
        response = self.client.post("/api/analysis/extraction-quality", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("quality_score", data)
        self.assertIn("quality_tier", data)
        self.assertIn("metrics", data)


if __name__ == "__main__":
    unittest.main()
