"""
Tests for Accessible PDF Metadata, Language Tags, PII Exclusion & Section Outlines (#1243).
Generates real ReportLab PDFs across report generators and verifies:
- `/Title`, `/Author`, `/Subject`, and Catalog `/Lang` are set
- `/Outlines` bookmark tree exists with main section headings
- Student PII (email, phone number, candidate name, raw resume text) never leaks into PDF metadata
"""

import os
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Minimal dotenv stub when running outside full virtualenv
if "dotenv" not in sys.modules:
    _dotenv = types.ModuleType("dotenv")
    _dotenv.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv

# Minimal python-docx stub when testing ReportLab PDF outputs without python-docx installed
try:
    import docx  # noqa: F401
except ImportError:
    _docx = types.ModuleType("docx")
    _shared = types.ModuleType("docx.shared")
    _enum = types.ModuleType("docx.enum")
    _enum_text = types.ModuleType("docx.enum.text")
    _oxml = types.ModuleType("docx.oxml")
    _oxml_ns = types.ModuleType("docx.oxml.ns")
    _shared.Inches = _shared.Pt = _shared.RGBColor = lambda *a, **k: None
    _enum_text.WD_ALIGN_PARAGRAPH = types.SimpleNamespace(CENTER=1, LEFT=0)
    _oxml.OxmlElement = lambda *a, **k: None
    _oxml_ns.qn = lambda x: x
    sys.modules["docx"] = _docx
    sys.modules["docx.shared"] = _shared
    sys.modules["docx.enum"] = _enum
    sys.modules["docx.enum.text"] = _enum_text
    sys.modules["docx.oxml"] = _oxml
    sys.modules["docx.oxml.ns"] = _oxml_ns

try:
    from PyPDF2 import PdfReader  # type: ignore
    HAS_PYPDF2 = True
except ImportError:
    PdfReader = None
    HAS_PYPDF2 = False

from utils.pdf_accessibility import (
    AccessibleDocTemplate,
    normalize_pdf_lang,
    sanitize_pdf_metadata_value,
)
from utils.report_generator import (
    generate_certificate_pdf,
    generate_company_cheat_sheet_pdf,
    generate_fallback_pdf_report,
    generate_interview_transcript_pdf,
    generate_pdf_report,
    generate_skills_gap_pdf,
    generate_student_preparation_summary_pdf,
)
from utils.resume_exporter import generate_optimized_resume_pdf
from utils.resume_generator import generate_resume_pdf


def _extract_pdf_metadata_raw(pdf_bytes: bytes) -> dict:
    """
    Parse ReportLab Info, Catalog `/Lang`, `/PageMode`, and `/Outlines` titles directly
    from generated PDF bytes without requiring external PDF reader binaries.
    """
    text = pdf_bytes.decode("latin-1", errors="ignore")

    def _find_info_field(name: str) -> str:
        # Matches PDF literal string `/Title (...)` or hex string `/Title <...>`
        m_lit = re.search(rf"/{name}\s*\(([^)]*)\)", text)
        if m_lit:
            return m_lit.group(1)
        m_hex = re.search(rf"/{name}\s*<([0-9A-Fa-f]+)>", text)
        if m_hex:
            raw_hex = bytes.fromhex(m_hex.group(1))
            if raw_hex.startswith(b"\xfe\xff"):
                return raw_hex.decode("utf-16-be", errors="ignore")
            return raw_hex.decode("latin-1", errors="ignore")
        return ""

    info = {
        "title": _find_info_field("Title"),
        "author": _find_info_field("Author"),
        "subject": _find_info_field("Subject"),
        "lang": _find_info_field("Lang"),
        "has_outlines": "/Outlines" in text and "/Type /Outlines" in text,
        "display_doc_title": "/DisplayDocTitle true" in text,
        "use_outlines": "/PageMode /UseOutlines" in text,
        "all_titles": re.findall(r"/Title\s*\(((?:\\.|[^()])*)\)", text),
    }
    return info


class TestPdfAccessibilityHelpers(unittest.TestCase):
    def test_sanitize_metadata_strips_emails_and_phones(self):
        dirty = "Report for alice.student@example.com +1 (555) 867-5309 - Google"
        clean = sanitize_pdf_metadata_value(dirty)
        self.assertNotIn("alice.student@example.com", clean)
        self.assertNotIn("867-5309", clean)
        self.assertIn("Google", clean)

        self.assertEqual(sanitize_pdf_metadata_value("bob@uni.edu", default="Fallback Title"), "Fallback Title")

    def test_normalize_pdf_lang_tags(self):
        self.assertEqual(normalize_pdf_lang("en"), "en-US")
        self.assertEqual(normalize_pdf_lang("hi"), "hi-IN")
        self.assertEqual(normalize_pdf_lang("en-GB"), "en-GB")
        self.assertEqual(normalize_pdf_lang(""), "en-US")


class TestGeneratedReportPdfMetadataAndOutlines(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.sample_analysis = {
            "id": "an_test_123",
            "company_name": "Google",
            "resume_filename": "alice_secret@example.com_resume.pdf",
            "created_at": "2026-11-28",
            "resume_text": "UNIQUE_RESUME_SECRET_BODY_9911 alice@example.com +1-555-234-9876",
            "results": {
                "resume_analysis": {
                    "ats_score": 84,
                    "summary": "Strong Python backend fundamentals.",
                    "strengths": ["Designed REST APIs in Flask"],
                    "weaknesses": ["Add latency numbers"],
                },
                "job_match": {
                    "match_percentage": 78,
                    "matched_skills": ["Python", "SQL"],
                    "missing_skills": ["Kubernetes"],
                    "top_5_resume_changes": ["Quantify API throughput improvements"],
                },
                "skill_gap": [
                    {
                        "skill": "Kubernetes",
                        "priority": "High",
                        "learning_resource": "Kubernetes official tutorials",
                        "project_suggestion": "Containerize and deploy a sample service",
                    }
                ],
                "learning_roadmap": [
                    {
                        "week": "Week 1",
                        "estimated_hours": 10,
                        "skills": ["Kubernetes"],
                        "topics": ["Pods and Deployments"],
                        "coding_practice": ["Two-pointer problems"],
                        "mini_projects": ["Deploy REST microservice"],
                        "interview_questions": ["How do Readiness probes work?"],
                    }
                ],
                "interview_questions": [
                    {
                        "category": "Technical",
                        "question": "Explain how indexing improves SQL query latency.",
                        "expected_focus": "B-Tree selectivity and write overhead",
                    }
                ],
                "overall_recommendation_summary": "Prioritize container orchestration and quantified impact bullets.",
            },
        }

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _assert_pdf_valid_metadata_and_no_pii(self, pdf_path: Path, expected_title_substr: str, expected_lang: str):
        raw_bytes = pdf_path.read_bytes()
        parsed = _extract_pdf_metadata_raw(raw_bytes)

        self.assertIn(expected_title_substr, parsed["title"])
        self.assertEqual(parsed["author"], "AI Campus Placement Agent")
        self.assertTrue(len(parsed["subject"]) > 5)
        self.assertEqual(parsed["lang"], expected_lang)
        self.assertTrue(parsed["has_outlines"], f"Expected /Outlines bookmark dictionary in {pdf_path.name}")
        self.assertTrue(parsed["display_doc_title"], f"Expected /DisplayDocTitle true in {pdf_path.name}")
        self.assertTrue(parsed["use_outlines"], f"Expected /PageMode /UseOutlines in {pdf_path.name}")

        meta_joined = f"{parsed['title']} | {parsed['author']} | {parsed['subject']}"
        for forbidden in (
            "alice_secret@example.com",
            "alice@example.com",
            "555-234-9876",
            "UNIQUE_RESUME_SECRET_BODY_9911",
            "Alice Student",
        ):
            self.assertNotIn(forbidden, meta_joined)

        if HAS_PYPDF2:
            reader = PdfReader(str(pdf_path))
            self.assertIn(expected_title_substr, reader.metadata.get("/Title", ""))
            self.assertEqual(reader.metadata.get("/Author"), "AI Campus Placement Agent")
            self.assertTrue(len(reader.outline) >= 1)

        return parsed

    def test_main_placement_report_sets_metadata_lang_outlines_and_excludes_pii(self):
        out_path = Path(self.tmp_dir.name) / "placement_report.pdf"
        generate_pdf_report(
            self.sample_analysis,
            str(out_path),
            language="en",
            customization={"student_name": "Alice Student", "target_role": "Backend Engineer"},
        )
        self.assertTrue(out_path.exists())
        parsed = self._assert_pdf_valid_metadata_and_no_pii(out_path, "Google", "en-US")

        # Main sections should appear in PDF outline titles
        all_titles_joined = " | ".join(parsed["all_titles"])
        self.assertIn("Executive", all_titles_joined)
        self.assertIn("Skill", all_titles_joined)

    def test_skills_gap_transcript_summary_certificate_cheatsheet_and_fallback_pdfs(self):
        skills_pdf = Path(self.tmp_dir.name) / "skills_gap.pdf"
        generate_skills_gap_pdf(self.sample_analysis, str(skills_pdf), language="es")
        self._assert_pdf_valid_metadata_and_no_pii(skills_pdf, "Google", "es-ES")

        skills_fallback_pdf = Path(self.tmp_dir.name) / "skills_gap_fallback.pdf"
        generate_skills_gap_pdf(self.sample_analysis, str(skills_fallback_pdf), language="hi")
        self._assert_pdf_valid_metadata_and_no_pii(skills_fallback_pdf, "Google", "en-US")

        transcript_pdf = Path(self.tmp_dir.name) / "transcript.pdf"
        generate_interview_transcript_pdf(
            {
                "role_type": "Backend Engineer",
                "difficulty": "Medium",
                "questions": [
                    {
                        "question": "Tell me about a scaling challenge.",
                        "category": "Technical",
                        "answer": "Used Redis caching.",
                        "evaluation": {
                            "technical_accuracy": 85,
                            "communication_score": 82,
                            "feedback": "Good concrete metrics.",
                            "suggestions": ["Mention eviction policy."],
                        },
                    }
                ],
            },
            str(transcript_pdf),
            company_name="Amazon",
        )
        t_parsed = self._assert_pdf_valid_metadata_and_no_pii(transcript_pdf, "Amazon", "en-US")
        self.assertGreaterEqual(len(t_parsed["all_titles"]), 2)

        summary_pdf = Path(self.tmp_dir.name) / "prep_summary.pdf"
        generate_student_preparation_summary_pdf(
            {
                "student_name": "Alice Student",
                "student_email": "alice@example.com",
                "ats_score": 82,
                "match_percentage": 76,
                "target_company": "Microsoft",
                "coding_stats": {"solved": 20, "attempted": 25},
                "interview_stats": {"sessions": 3, "average_score": 80},
                "checklist_stats": {"completed": 4, "total": 10},
                "skill_gaps": ["Docker"],
            },
            str(summary_pdf),
            language="en",
        )
        self._assert_pdf_valid_metadata_and_no_pii(summary_pdf, "Student Placement Preparation Summary", "en-US")

        cert_pdf = Path(self.tmp_dir.name) / "certificate.pdf"
        generate_certificate_pdf(self.sample_analysis, str(cert_pdf))
        self._assert_pdf_valid_metadata_and_no_pii(cert_pdf, "Placement Readiness Certificate", "en-US")

        cheat_pdf = Path(self.tmp_dir.name) / "cheat_sheet.pdf"
        generate_company_cheat_sheet_pdf(
            "TCS",
            {
                "overview": "Global IT consulting enterprise.",
                "hiring_process": "NQT -> Technical -> HR",
                "frequent_topics": ["SQL", "OOP"],
                "required_skills": ["Python", "SQL"],
                "prep_tips": "Revise SQL joins.",
            },
            str(cheat_pdf),
            skill_gaps=["Dynamic Programming"],
        )
        self._assert_pdf_valid_metadata_and_no_pii(cheat_pdf, "TCS Interview Revision Cheat Sheet", "en-US")

        fallback_pdf = Path(self.tmp_dir.name) / "fallback.pdf"
        generate_fallback_pdf_report("Sample diagnostic", str(fallback_pdf), report_type="Placement Report")
        self._assert_pdf_valid_metadata_and_no_pii(fallback_pdf, "Recovery Notice", "en-US")

    def test_resume_pdf_excludes_candidate_email_phone_from_metadata_and_sets_outlines(self):
        pdf_bytes = generate_resume_pdf(
            {
                "candidate_name": "Alice Student",
                "email": "alice@example.com",
                "phone": "+1-555-867-5309",
                "summary": "Backend engineer experienced in Python.",
                "skills": ["Python", "SQL"],
                "experience": [{"role": "SWE Intern", "company": "Acme", "duration": "2026", "bullets": ["Built APIs"]}],
            }
        )
        parsed = _extract_pdf_metadata_raw(pdf_bytes)
        self.assertEqual(parsed["title"], "ATS-Compliant Resume")
        self.assertEqual(parsed["author"], "AI Campus Placement Agent")
        self.assertEqual(parsed["lang"], "en-US")
        self.assertTrue(parsed["has_outlines"])

        meta_joined = f"{parsed['title']} | {parsed['author']} | {parsed['subject']}"
        self.assertNotIn("alice@example.com", meta_joined)
        self.assertNotIn("867-5309", meta_joined)
        self.assertNotIn("Alice Student", meta_joined)
        self.assertNotIn("Backend engineer", meta_joined)
        all_titles = " | ".join(parsed["all_titles"])
        self.assertIn("SUMMARY", all_titles)
        self.assertIn("TECHNICAL SKILLS", all_titles)

    def test_optimized_resume_pdf_sets_metadata_lang_and_excludes_pii(self):
        import config

        orig_folder = config.REPORT_FOLDER
        config.REPORT_FOLDER = self.tmp_dir.name
        try:
            out_path = generate_optimized_resume_pdf(
                ["Engineered asynchronous APIs reducing p95 latency by 35%."],
                metadata={
                    "candidate_name": "Alice Student",
                    "company_name": "Flipkart",
                    "role_target": "SDE-1",
                },
            )
            self._assert_pdf_valid_metadata_and_no_pii(Path(out_path), "Flipkart", "en-US")
        finally:
            config.REPORT_FOLDER = orig_folder


if __name__ == "__main__":
    unittest.main()
