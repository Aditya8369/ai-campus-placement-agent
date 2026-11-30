"""
Tests for Source-Evidence View for Skill-Gap Results (Issue #795)
=================================================================
Validates snippet extraction with boundary alignment, evidence attribution
(unmet gaps, demonstrated skills, inferred gaps), confidence rationales,
and the analysis source-evidence endpoint.
"""

import json
import unittest
from unittest.mock import patch, MagicMock

from app import create_app
from utils.source_evidence_service import (
    extract_context_snippets,
    build_skill_source_evidence,
    generate_source_evidence_map,
)


class TestSourceEvidenceService(unittest.TestCase):
    """Test suite for source-evidence mapping and skill-gap attribution."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_extract_context_snippets(self):
        """Extracts context surrounding occurrences of keywords."""
        text = "Candidate has 3 years of hands-on experience with Kubernetes deployments in production."
        snippets = extract_context_snippets(text, "Kubernetes", context_window=20)
        self.assertEqual(len(snippets), 1)
        self.assertEqual(snippets[0]["matched_term"].lower(), "kubernetes")
        self.assertIn("Kubernetes deployments", snippets[0]["snippet"])

    def test_build_skill_source_evidence_unmet_gap(self):
        """Identifies unmet gaps when a requirement appears in JD but is absent from resume."""
        jd = "Required qualifications: Expert level knowledge of Docker and Microservices."
        resume = "Software engineer skilled in Python and Django."

        evidence = build_skill_source_evidence("Docker", resume_text=resume, job_description=jd)
        self.assertEqual(evidence["status"], "unmet_gap")
        self.assertEqual(evidence["category"], "Missing Requirement")
        self.assertEqual(evidence["confidence"], "High")
        self.assertTrue(evidence["job_description_evidence"]["found"])
        self.assertFalse(evidence["resume_evidence"]["found"])

    def test_build_skill_source_evidence_demonstrated_skill(self):
        """Identifies demonstrated skills when present in both JD and resume."""
        jd = "Looking for Python specialists."
        resume = "Built RESTful web services in Python for 4 years."

        evidence = build_skill_source_evidence("Python", resume_text=resume, job_description=jd)
        self.assertEqual(evidence["status"], "partial_or_demonstrated")
        self.assertEqual(evidence["category"], "Demonstrated Skill")
        self.assertEqual(evidence["confidence"], "Verified")
        self.assertTrue(evidence["job_description_evidence"]["found"])
        self.assertTrue(evidence["resume_evidence"]["found"])

    def test_generate_source_evidence_map(self):
        """Generates comprehensive dossier for gaps and matched skills."""
        skill_gaps = [
            {"skill": "Docker", "importance": "High"},
            {"skill": "GraphQL", "importance": "Medium"},
        ]
        matched = ["Python", "Git"]
        jd = "Requirements: Python, Docker, and AWS."
        resume = "Skills: Python, Git, and Linux."

        report = generate_source_evidence_map(
            skill_gaps=skill_gaps,
            resume_text=resume,
            job_description=jd,
            matched_skills=matched,
        )

        self.assertTrue(report["success"])
        self.assertEqual(report["total_gaps"], 2)
        self.assertEqual(len(report["evidence_dossier"]), 2)
        self.assertEqual(len(report["matched_skills_dossier"]), 2)

    def test_api_get_analysis_source_evidence_success(self):
        """GET /api/analysis/<id>/source-evidence returns evidence JSON."""
        mock_analysis = {
            "id": "analysis-123",
            "student_id": "test_student",
            "resume_text": "Experienced in React and CSS.",
            "job_description": "We require React, TypeScript, and Docker.",
            "analysis_json": json.dumps({
                "job_match": {
                    "matched_skills": ["React"],
                    "missing_skills": ["Docker", "TypeScript"],
                },
                "skill_gap": [
                    {"skill": "Docker", "importance": "High"},
                    {"skill": "TypeScript", "importance": "High"},
                ],
            }),
        }

        with patch("routes.analysis.get_analysis", return_value=mock_analysis), \
             patch("routes.analysis._is_student_authorized", return_value=True):
            response = self.client.get("/api/analysis/analysis-123/source-evidence")
            self.assertEqual(response.status_code, 200)
            data = response.get_json()
            self.assertTrue(data["success"])
            self.assertIn("evidence_dossier", data)
            self.assertEqual(len(data["evidence_dossier"]), 2)


if __name__ == "__main__":
    unittest.main()
