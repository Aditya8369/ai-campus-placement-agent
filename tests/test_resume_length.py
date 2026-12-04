import io
from pathlib import Path
import unittest
import zipfile

from utils.resume_length_service import analyze_resume_length


REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_sample_pdf_bytes(num_pages: int) -> bytes:
    page_objs = "\n".join(
        f"{i + 3} 0 obj\n<< /Type /Page /Parent 2 0 R >>\nendobj"
        for i in range(num_pages)
    )
    pdf_text = (
        "%PDF-1.4\n"
        "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        f"2 0 obj\n<< /Type /Pages /Count {num_pages} >>\nendobj\n"
        f"{page_objs}\n%%EOF\n"
    )
    return pdf_text.encode("latin-1")


def _make_sample_docx_bytes(paragraphs: list[str], pages: int = 1) -> bytes:
    buf = io.BytesIO()
    p_xml = "".join(
        f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" for text in paragraphs
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{p_xml}</w:body></w:document>"
    )
    app_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        f"<Pages>{pages}</Pages></Properties>"
    )
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("docProps/app.xml", app_xml)
    return buf.getvalue()


class ResumeLengthTests(unittest.TestCase):
    def test_pdf_and_docx_page_and_word_counts_are_accurate(self):
        pdf_bytes = _make_sample_pdf_bytes(2)
        sample_text = " ".join(["python"] * 180)
        pdf_res = analyze_resume_length(
            file_input=pdf_bytes,
            resume_text=sample_text,
            filename="fresher_resume.pdf",
        )
        self.assertEqual(pdf_res["page_count"], 2)
        self.assertEqual(pdf_res["word_count"], 180)

        docx_bytes = _make_sample_docx_bytes(
            ["Software Engineer Resume", "Built Python Flask REST APIs with SQLite database"],
            pages=1,
        )
        docx_res = analyze_resume_length(
            file_input=docx_bytes,
            filename="resume.docx",
        )
        self.assertEqual(docx_res["page_count"], 1)
        self.assertEqual(docx_res["word_count"], 11)

    def test_fresher_two_page_flagged_and_short_resume_flagged(self):
        long_fresher_text = " ".join(["project"] * 220)
        fresher_res = analyze_resume_length(
            file_input=_make_sample_pdf_bytes(2),
            resume_text=long_fresher_text,
            filename="fresher.pdf",
        )
        self.assertTrue(fresher_res["is_fresher"])
        self.assertEqual(fresher_res["status"], "too_long")
        self.assertTrue(fresher_res["flagged"])
        self.assertIn("1-page", fresher_res["message"])

        short_res = analyze_resume_length(resume_text="Python developer seeking internship")
        self.assertEqual(short_res["status"], "too_short")
        self.assertTrue(short_res["flagged"])

    def test_experienced_candidate_gets_neutral_message_for_two_pages(self):
        exp_text = (
            "Senior Software Engineer with 4 years of experience building distributed backend systems. "
            + " ".join(["microservices"] * 250)
        )
        exp_res = analyze_resume_length(
            file_input=_make_sample_pdf_bytes(2),
            resume_text=exp_text,
            filename="experienced.pdf",
        )
        self.assertFalse(exp_res["is_fresher"])
        self.assertEqual(exp_res["status"], "optimal")
        self.assertFalse(exp_res["flagged"])
        self.assertIn("experienced candidate", exp_res["message"].lower())
        self.assertNotIn("fresher", exp_res["message"].lower())

    def test_section_space_breakdown_shows_largest_sections_first(self):
        structured_resume = """
        Education
        Bachelor of Technology in Computer Science.

        Projects
        Built a distributed placement tracker with Python Flask PostgreSQL Redis Docker and automated CI pipelines.
        Implemented full-text search, role templates, and PDF export reporting for campus students.

        Skills
        Python SQL Git
        """
        res = analyze_resume_length(resume_text=structured_resume)
        breakdown = res["section_breakdown"]
        self.assertGreaterEqual(len(breakdown), 3)
        self.assertEqual(breakdown[0]["section"], "Projects")
        self.assertGreater(breakdown[0]["percentage"], breakdown[1]["percentage"])

    def test_thresholds_are_configurable_without_code_changes(self):
        text_200_words = " ".join(["backend"] * 200)
        default_res = analyze_resume_length(resume_text=text_200_words)
        self.assertEqual(default_res["status"], "optimal")

        custom_env = {
            "RESUME_MIN_WORDS": "250",
            "RESUME_MAX_WORDS": "500",
            "RESUME_FRESHER_MAX_PAGES": "2",
        }
        overridden_res = analyze_resume_length(resume_text=text_200_words, environ=custom_env)
        self.assertEqual(overridden_res["status"], "too_short")
        self.assertTrue(overridden_res["flagged"])
        self.assertEqual(overridden_res["thresholds"]["min_words"], 250)
        self.assertEqual(overridden_res["thresholds"]["fresher_max_pages"], 2)

    def test_dashboard_and_routes_integrate_length_analysis(self):
        dashboard = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="resumeLengthCard"', dashboard)
        self.assertIn("Space Used by Section", dashboard)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/api/resume/length-analysis", analysis_py)
        self.assertIn("analyze_resume_length", analysis_py)


if __name__ == "__main__":
    unittest.main()
