"""Tests for PDF Title, Language Metadata, Section Outline, and Text Extraction (#2065)."""

import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

if "dotenv" not in sys.modules:
    _dotenv = types.ModuleType("dotenv")
    _dotenv.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv

try:
    from PyPDF2 import PdfReader  # type: ignore

    HAS_PYPDF2 = True
except ImportError:
    PdfReader = None
    HAS_PYPDF2 = False

HAS_PDFINFO = shutil.which("pdfinfo") is not None
HAS_PDFTOTEXT = shutil.which("pdftotext") is not None

from utils.report_generator import (  # noqa: E402
    generate_pdf_report,
    generate_skills_gap_pdf,
    generate_student_preparation_summary_pdf,
)


def _unescape_pdf_literal(raw: str) -> str:
    return (
        raw.replace(r"\(", "(")
        .replace(r"\)", ")")
        .replace(r"\\", "\\")
    )


def _read_pdf_structure(pdf_path: Path) -> dict:
    raw_bytes = pdf_path.read_bytes()
    text = raw_bytes.decode("latin-1", errors="ignore")

    info_title_match = re.search(r"/Subject\s*\([^)]*\)\s*/Title\s*\(((?:\\.|[^()])*)\)", text)
    if not info_title_match:
        info_title_match = re.search(r"/Author\s*\([^)]*\).*?/Title\s*\(((?:\\.|[^()])*)\)", text, re.DOTALL)
    info_title = _unescape_pdf_literal(info_title_match.group(1)) if info_title_match else ""

    lang_match = re.search(r"/Lang\s*\(((?:\\.|[^()])*)\)", text)
    lang = _unescape_pdf_literal(lang_match.group(1)) if lang_match else ""

    outline_titles = [
        _unescape_pdf_literal(m)
        for m in re.findall(
            r"/Parent\s+\d+\s+0\s+R(?:\s+/Prev\s+\d+\s+0\s+R)?\s+/Title\s*\(((?:\\.|[^()])*)\)",
            text,
        )
    ]
    if not outline_titles:
        all_titles = [_unescape_pdf_literal(m) for m in re.findall(r"/Title\s*\(((?:\\.|[^()])*)\)", text)]
        outline_titles = [t for t in all_titles if t != info_title]

    return {
        "title": info_title,
        "lang": lang,
        "display_doc_title": "/DisplayDocTitle true" in text,
        "has_outlines": "/Outlines" in text and "/Type /Outlines" in text,
        "use_outlines": "/PageMode /UseOutlines" in text,
        "outline_titles": outline_titles,
    }


class TestGeneratedReportMetadataOutlineAndText2065(unittest.TestCase):
    """Verify PDF title, DisplayDocTitle, language, section bookmarks, and text extraction."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.sample_analysis = {
            "id": "an_2065",
            "company_name": "Acme Robotics",
            "resume_filename": "candidate_cv.pdf",
            "created_at": "2026-12-18",
            "results": {
                "resume_analysis": {
                    "ats_score": 88,
                    "summary": "Strong systems engineering and backend API experience.",
                    "overall_recommendation": "Deepen distributed systems case studies.",
                    "strengths": ["Designed fault-tolerant Python workers"],
                    "weaknesses": ["Include p99 latency numbers"],
                    "grammar_suggestions": ["Use concise active verbs"],
                    "formatting_suggestions": ["Keep section headers uniform"],
                },
                "job_match": {
                    "match_percentage": 81,
                    "matched_skills": ["Python", "SQL"],
                    "missing_skills": ["Kubernetes"],
                    "top_5_resume_changes": ["Quantify queue throughput under peak load"],
                },
                "skill_gap": [
                    {
                        "skill": "Kubernetes",
                        "priority": "High",
                        "learning_time": "2 weeks",
                        "learning_resource": "Kubernetes Official Tutorials",
                        "project_suggestion": "Deploy Flask worker on k3s",
                    }
                ],
                "learning_roadmap": [
                    {
                        "week": "Week 1",
                        "estimated_hours": 10,
                        "topics": ["Pods and Deployments"],
                        "coding_practice": ["Graph BFS and Shortest Path"],
                        "mini_projects": ["Containerized REST microservice"],
                        "interview_questions": ["How do liveness and readiness probes differ?"],
                        "revision_tasks": ["Review Docker layer caching"],
                    }
                ],
            },
        }

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_generated_report_sets_title_lang_display_pref_and_outline(self):
        report_path = Path(self.tmp_dir.name) / "random_file_name_999.pdf"
        generate_pdf_report(self.sample_analysis, str(report_path), language="en")
        self.assertTrue(report_path.is_file())

        parsed = _read_pdf_structure(report_path)
        self.assertIn("Acme Robotics", parsed["title"])
        self.assertNotIn("random_file_name_999", parsed["title"])
        self.assertEqual(parsed["lang"], "en-US")
        self.assertTrue(parsed["display_doc_title"], "ViewerPreferences must set DisplayDocTitle true")
        self.assertTrue(parsed["has_outlines"], "PDF must contain an /Outlines bookmark tree")
        self.assertTrue(parsed["use_outlines"], "PDF catalog should default PageMode to UseOutlines")

        outline_joined = " | ".join(parsed["outline_titles"])
        for expected_section in (
            "Executive Resume Summary",
            "Resume Analysis Details",
            "Skill Gap Assessment",
            "6-Week Learning Roadmap",
            "Week 1 (10 Hours)",
        ):
            self.assertIn(expected_section, outline_joined)

        if HAS_PDFINFO:
            pdfinfo_out = subprocess.check_output(["pdfinfo", str(report_path)], text=True)
            self.assertIn("Title:", pdfinfo_out)
            self.assertIn("Acme Robotics", pdfinfo_out)

        if HAS_PDFTOTEXT:
            extracted = subprocess.check_output(["pdftotext", str(report_path), "-"], text=True)
            self.assertIn("Acme Robotics", extracted)
            self.assertIn("Kubernetes", extracted)
            self.assertIn("Strong systems engineering", extracted)

        if HAS_PYPDF2:
            reader = PdfReader(str(report_path))
            self.assertIn("Acme Robotics", reader.metadata.get("/Title", ""))
            self.assertGreaterEqual(len(reader.outline), 3)
            page_text = "\n".join((page.extract_text() or "") for page in reader.pages)
            self.assertIn("Acme Robotics", page_text)
            self.assertIn("Kubernetes", page_text)

    def test_secondary_reports_preserve_localized_lang_metadata_and_outline(self):
        gap_path = Path(self.tmp_dir.name) / "gap_es.pdf"
        generate_skills_gap_pdf(self.sample_analysis, str(gap_path), language="es")
        gap_parsed = _read_pdf_structure(gap_path)
        self.assertEqual(gap_parsed["lang"], "es-ES")
        self.assertTrue(gap_parsed["display_doc_title"])
        self.assertTrue(gap_parsed["has_outlines"])
        self.assertIn("Acme Robotics", gap_parsed["title"])

        summary_path = Path(self.tmp_dir.name) / "prep_summary.pdf"
        generate_student_preparation_summary_pdf(
            {
                "target_company": "Beta Systems",
                "ats_score": 80,
                "match_percentage": 75,
                "coding_stats": {"solved": 12, "attempted": 15},
                "interview_stats": {"sessions": 2, "average_score": 78},
                "checklist_stats": {"completed": 3, "total": 5},
                "skill_gaps": ["Redis"],
            },
            str(summary_path),
            language="en",
        )
        sum_parsed = _read_pdf_structure(summary_path)
        self.assertEqual(sum_parsed["lang"], "en-US")
        self.assertEqual(sum_parsed["title"], "Student Placement Preparation Summary")
        self.assertTrue(sum_parsed["display_doc_title"])
        self.assertTrue(sum_parsed["has_outlines"])

        if HAS_PDFTOTEXT:
            extracted_summary = subprocess.check_output(["pdftotext", str(summary_path), "-"], text=True)
            self.assertIn("Placement Preparation Progress Summary", extracted_summary)
            self.assertIn("Redis", extracted_summary)


if __name__ == "__main__":
    unittest.main()
