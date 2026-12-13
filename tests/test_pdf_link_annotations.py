"""
Tests for PDF Clickable Hyperlink Annotation vs. Plain-Text URL Detection (#1242).
Uses small sample PDFs generated in memory with ReportLab (with and without `/Link` annotations)
and asserts ZERO outbound network requests are made.
"""

import io
import socket
import sys
import types
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Minimal dotenv stub when running outside full virtualenv
if "dotenv" not in sys.modules:
    _dotenv = types.ModuleType("dotenv")
    _dotenv.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv

from utils.pdf_link_inspector import audit_pdf_resume_links


def _build_pdf_with_annotations() -> bytes:
    """Create a small sample PDF containing clickable `/Link` annotations."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.setFont("Helvetica", 11)
    c.drawString(72, 720, "Alice Dev - Software Engineer")
    c.drawString(72, 700, "GitHub: https://github.com/alicedev")
    c.linkURL("https://github.com/alicedev", (115, 696, 290, 712), relative=1)
    c.drawString(72, 680, "LinkedIn: https://linkedin.com/in/alicedev")
    c.linkURL("https://linkedin.com/in/alicedev", (125, 676, 320, 692), relative=1)
    c.drawString(72, 660, "Portfolio: https://alicedev.dev")
    c.linkURL("https://alicedev.dev", (125, 656, 260, 672), relative=1)
    c.showPage()
    c.save()
    return buf.getvalue()


def _build_pdf_without_annotations() -> bytes:
    """Create a small sample PDF where URLs exist only as plain text (no `/Link` annotations)."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.setFont("Helvetica", 11)
    c.drawString(72, 720, "Bob Dev - Backend Engineer")
    c.drawString(72, 700, "GitHub: https://github.com/bobdev")
    c.drawString(72, 680, "LinkedIn: linkedin.com/in/bob-dev")
    c.drawString(72, 660, "Skills: React.js, Node.js, resume.pdf | Email: bob@example.com")
    c.showPage()
    c.save()
    return buf.getvalue()


def _build_pdf_with_malformed_and_missing_links() -> bytes:
    """Create a small sample PDF with malformed domains and no GitHub/LinkedIn."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    style = getSampleStyleSheet()["Normal"]
    doc.build(
        [
            Paragraph("Carol Engineer - Technical Candidate", style),
            Paragraph("Broken Link: https://notadomain", style),
            Paragraph("Incomplete GitHub: https://github.com/", style),
            Paragraph('LinkedIn: <link href="https://linkedin.com/pub/carol">Profile</link>', style),
        ]
    )
    return buf.getvalue()


def _build_pdf_no_links_text_only() -> bytes:
    """Create a small sample PDF with technical skills and zero profile URLs."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.setFont("Helvetica", 11)
    c.drawString(72, 720, "Dan Candidate - Backend Developer")
    c.drawString(72, 700, "Skills: Python, SQL, Docker, Kubernetes")
    c.showPage()
    c.save()
    return buf.getvalue()


class TestPdfLinkAnnotationsAudit(unittest.TestCase):
    def test_pdf_with_real_link_annotations_is_not_flagged_and_makes_no_network_calls(self):
        pdf_bytes = _build_pdf_with_annotations()

        with patch.object(socket, "create_connection", side_effect=AssertionError("Network call forbidden")), \
             patch.object(urllib.request, "urlopen", side_effect=AssertionError("Network call forbidden")):
            result = audit_pdf_resume_links(pdf_bytes, target_role="Software Engineer")

        self.assertEqual(result["network_calls_made"], 0)
        self.assertFalse(result["has_issues"])
        self.assertFalse(result["has_unlinked_urls"])
        self.assertEqual(result["plain_text_links"], [])
        self.assertEqual(result["malformed_links"], [])
        self.assertTrue(result["has_github"])
        self.assertTrue(result["has_linkedin"])
        self.assertEqual(result["missing_profiles"], [])
        self.assertGreaterEqual(len(result["clickable_links"]), 3)

    def test_plain_text_urls_are_listed_with_clickable_suggestion(self):
        pdf_bytes = _build_pdf_without_annotations()

        with patch.object(socket, "create_connection", side_effect=AssertionError("Network call forbidden")), \
             patch.object(urllib.request, "urlopen", side_effect=AssertionError("Network call forbidden")):
            result = audit_pdf_resume_links(pdf_bytes, target_role="Backend Engineer")

        self.assertEqual(result["network_calls_made"], 0)
        self.assertTrue(result["has_issues"])
        self.assertTrue(result["has_unlinked_urls"])
        urls = [item["url"] for item in result["plain_text_links"]]
        self.assertIn("https://github.com/bobdev", urls)
        self.assertIn("linkedin.com/in/bob-dev", urls)

        # Tech tokens / filenames / emails must NOT be treated as plain-text links
        all_detected = urls + [m["url"] for m in result["malformed_links"]]
        for non_url in ("React.js", "Node.js", "resume.pdf", "bob@example.com"):
            self.assertNotIn(non_url, all_detected)

        for item in result["plain_text_links"]:
            self.assertFalse(item["is_clickable"])
            self.assertIn("clickable", item["suggestion"].lower())

    def test_malformed_domains_and_missing_tech_profiles_reported(self):
        malformed_pdf = _build_pdf_with_malformed_and_missing_links()
        res_bad = audit_pdf_resume_links(malformed_pdf, target_role="Software Development Engineer")
        self.assertTrue(res_bad["has_issues"])
        self.assertTrue(res_bad["has_malformed_links"])
        bad_urls = [m["url"] for m in res_bad["malformed_links"]]
        self.assertTrue(any("notadomain" in u for u in bad_urls))
        self.assertTrue(any("github.com" in u for u in bad_urls))
        self.assertTrue(any("linkedin.com/pub/carol" in u for u in bad_urls))

        no_links_pdf = _build_pdf_no_links_text_only()
        res_tech = audit_pdf_resume_links(no_links_pdf, target_role="Full Stack Engineer")
        self.assertTrue(res_tech["missing_github"])
        self.assertTrue(res_tech["missing_linkedin"])
        self.assertEqual(res_tech["missing_profiles"], ["GitHub", "LinkedIn"])
        self.assertTrue(res_tech["has_issues"])

        res_hr = audit_pdf_resume_links(no_links_pdf, target_role="HR Specialist")
        self.assertFalse(res_hr["missing_github"])
        self.assertFalse(res_hr["missing_linkedin"])
        self.assertEqual(res_hr["missing_profiles"], [])
        self.assertFalse(res_hr["has_issues"])

    def test_dashboard_renders_link_audit_alerts_and_verified_badge(self):
        dash_src = (PROJECT_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        start_marker = "<!-- PDF Hyperlink Annotation & Profile Link Audit Card (#1242) -->"
        end_marker = "<!-- Resume Profile Links Health Card (#845) -->"
        snippet = dash_src[dash_src.index(start_marker):dash_src.index(end_marker)]

        env = Environment(loader=FileSystemLoader(str(PROJECT_ROOT / "templates")))
        tpl = env.from_string(snippet)

        html_clean = tpl.render(
            pdf_link_audit={
                "has_issues": False,
                "summary": "All detected resume links have valid domains and clickable PDF hyperlink annotations.",
                "plain_text_links": [],
                "malformed_links": [],
                "missing_profiles": [],
            },
            analysis=None,
            format_compat=None,
        )
        soup_clean = BeautifulSoup(html_clean, "html.parser")
        self.assertIn("Clickable Links Verified", soup_clean.get_text(" ", strip=True))
        self.assertIsNone(soup_clean.find(id="plainTextLinksAlert"))

        html_warn = tpl.render(
            pdf_link_audit={
                "has_issues": True,
                "summary": "PDF link check found: 1 plain-text URL(s).",
                "plain_text_links": [
                    {
                        "url": "https://github.com/bobdev",
                        "suggestion": "Make 'https://github.com/bobdev' a clickable hyperlink before exporting to PDF.",
                    }
                ],
                "malformed_links": [
                    {
                        "url": "https://notadomain",
                        "reason": "Malformed domain name",
                        "suggestion": "Include a valid full domain.",
                    }
                ],
                "missing_profiles": ["LinkedIn"],
            },
            analysis=None,
            format_compat=None,
        )
        soup_warn = BeautifulSoup(html_warn, "html.parser")
        self.assertIsNotNone(soup_warn.find(id="plainTextLinksAlert"))
        self.assertIsNotNone(soup_warn.find(id="malformedDomainLinksAlert"))
        self.assertIsNotNone(soup_warn.find(id="missingTechProfilesAlert"))
        self.assertIn("https://github.com/bobdev", soup_warn.get_text(" ", strip=True))


if __name__ == "__main__":
    unittest.main()
