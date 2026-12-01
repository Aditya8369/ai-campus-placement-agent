"""
Tests for Automatic Duplicate Analysis Detection (Issue #797)
=============================================================
Validates normalized SHA-256 content hashing, database query matching for identical
prior submissions, recommendation messaging, and the /api/analysis/check-duplicate endpoint.
"""

import unittest
from unittest.mock import patch, MagicMock

from app import create_app
from utils.duplicate_analysis_detector import (
    compute_analysis_content_hash,
    find_existing_duplicate_analysis,
    check_for_duplicate_submission,
)


class TestDuplicateAnalysisDetector(unittest.TestCase):
    """Test suite for duplicate analysis detection and hashing."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_compute_analysis_content_hash_consistency(self):
        """Generates identical hashes for inputs with variable whitespace and casing."""
        hash1 = compute_analysis_content_hash(
            resume_text="Senior Python Developer with 5 years experience.",
            job_description="Looking for Python backend engineer.",
            target_company="Google",
            target_role="Software Engineer",
        )
        hash2 = compute_analysis_content_hash(
            resume_text="  SENIOR PYTHON   DEVELOPER with 5 years experience.  ",
            job_description="Looking for Python   backend engineer.\n",
            target_company="google",
            target_role="software engineer",
        )
        self.assertEqual(hash1, hash2)

    def test_compute_analysis_content_hash_differentiation(self):
        """Generates different hashes when content differs."""
        h1 = compute_analysis_content_hash("Resume A", "JD A")
        h2 = compute_analysis_content_hash("Resume B", "JD A")
        self.assertNotEqual(h1, h2)

    def test_check_for_duplicate_submission_not_found(self):
        """Returns is_duplicate=False when no prior match exists."""
        with patch("utils.duplicate_analysis_detector.find_existing_duplicate_analysis", return_value=None):
            res = check_for_duplicate_submission(
                student_id="student_1",
                resume_text="New unique resume text",
                job_description="New job description",
            )
            self.assertFalse(res["is_duplicate"])
            self.assertIsNone(res["existing_analysis_id"])

    def test_check_for_duplicate_submission_found(self):
        """Returns is_duplicate=True and existing report url when match exists."""
        mock_dup = {
            "id": "analysis-existing-999",
            "student_id": "student_1",
            "target_role": "Backend Dev",
            "target_company": "Amazon",
            "created_at": "2026-11-20 14:30:00",
            "ats_score": 88,
            "readiness_score": 85,
            "hash": "abc123hash",
        }
        with patch("utils.duplicate_analysis_detector.find_existing_duplicate_analysis", return_value=mock_dup):
            res = check_for_duplicate_submission(
                student_id="student_1",
                resume_text="Existing resume",
                job_description="Existing JD",
            )
            self.assertTrue(res["is_duplicate"])
            self.assertEqual(res["existing_analysis_id"], "analysis-existing-999")
            self.assertIn("analysis-existing-999", res["report_url"])
            self.assertIn("88", res["message"])

    def test_api_check_duplicate_analysis_endpoint(self):
        """POST /api/analysis/check-duplicate returns duplicate detection JSON."""
        payload = {
            "student_id": "student_1",
            "resume_text": "Sample test resume",
            "job_description": "Sample test JD",
        }
        response = self.client.post("/api/analysis/check-duplicate", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("is_duplicate", data)
        self.assertIn("content_hash", data)


if __name__ == "__main__":
    unittest.main()
