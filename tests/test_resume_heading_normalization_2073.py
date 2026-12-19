import sys
import types
import unittest

try:
    import PyPDF2  # noqa: F401
    import PyPDF2.errors  # noqa: F401
except ImportError:
    _fake_pypdf2 = types.ModuleType("PyPDF2")
    _fake_pypdf2.__path__ = []

    class _DummyPdfReader:
        def __init__(self, *args, **kwargs):
            self.pages = []
            self.is_encrypted = False

    _fake_pypdf2_errors = types.ModuleType("PyPDF2.errors")

    class PdfReadError(Exception):
        pass

    _fake_pypdf2_errors.PdfReadError = PdfReadError
    _fake_pypdf2.PdfReader = _DummyPdfReader
    _fake_pypdf2.errors = _fake_pypdf2_errors
    sys.modules["PyPDF2"] = _fake_pypdf2
    sys.modules["PyPDF2.errors"] = _fake_pypdf2_errors

from utils.ats_score_service import extract_resume_sections
from utils.pdf_reader import standardize_resume_sections
from utils.resume_heading_normalizer import (
    SECTION_SYNONYMS,
    match_section_heading,
    normalize_heading_text,
)
from utils.resume_section_parser import parse_resume_sections
from utils.resume_section_validator import ResumeSectionValidator
from utils.section_order_service import detect_resume_section_order


class TestHeadingNormalizationAndSynonyms(unittest.TestCase):
    def test_normalizes_at_least_eight_heading_styles(self):
        styled_cases = [
            # 1. Letter-spaced uppercase single word
            ("E D U C A T I O N", "education"),
            # 2. Letter-spaced uppercase multi-word (wide & single spaces)
            ("W O R K   H I S T O R Y", "experience"),
            ("W O R K H I S T O R Y", "experience"),
            # 3. Box-drawing / horizontal line decorations
            ("═════ T E C H N I C A L   S K I L L S ═════", "skills"),
            # 4. Markdown / ASCII repeated divider decorators
            ("### --- ACADEMIC PROJECTS ---", "projects"),
            # 5. Decorative Unicode symbols (stars, diamonds, arrows)
            ("★ CORE COMPETENCIES ★", "skills"),
            ("◆ A C A D E M I C   C R E D E N T I A L S ◆", "education"),
            # 6. Bracketed & piped framing
            ("[ E M P L O Y M E N T   H I S T O R Y ]", "experience"),
            ("| S E L E C T E D   P R O J E C T S |", "projects"),
            # 7. Numbered template headings
            ("01. Career Summary", "summary"),
            ("II - Honors & Awards", "certifications"),
            # 8. Dotted initials & Unicode mathematical bold / fullwidth capitals
            ("E.D.U.C.A.T.I.O.N", "education"),
            ("𝐄𝐗𝐏𝐄𝐑𝐈𝐄𝐍𝐂𝐄", "experience"),
            ("ＴＥＣＨＮＩＣＡＬ   ＳＫＩＬＬＳ", "skills"),
        ]

        for raw_heading, expected_section in styled_cases:
            matched = match_section_heading(raw_heading)
            self.assertIsNotNone(matched, f"Expected heading to match: {raw_heading!r}")
            self.assertEqual(matched[0], expected_section, f"Mismatch for {raw_heading!r}")

    def test_synonym_coverage_and_false_positive_guards(self):
        self.assertIn("work history", SECTION_SYNONYMS["experience"])
        self.assertIn("technical skills", SECTION_SYNONYMS["skills"])
        self.assertIn("areas of expertise", SECTION_SYNONYMS["skills"])
        self.assertIn("selected projects", SECTION_SYNONYMS["projects"])
        self.assertIn("academic credentials", SECTION_SYNONYMS["education"])

        # Sentences/bullets mentioning synonym words must not match as headings
        non_headings = [
            "• Built work history dashboard using Flask and SQL.",
            "Improved technical skills workshop attendance by 40%.",
            "Implemented selected projects during summer internship.",
            "jane.doe@example.com | github.com/janedoe",
            "────────────────────────",
        ]
        for line in non_headings:
            self.assertIsNone(match_section_heading(line), f"False positive heading match: {line!r}")

        self.assertEqual(normalize_heading_text("  ~~~  W O R K   H I S T O R Y :  ~~~ "), "work history")

    def test_section_order_and_content_boundaries_remain_exact(self):
        design_resume = """
Riya Sharma
riya.sharma@example.com | +1-555-0142 | linkedin.com/in/riyasharma

01. C A R E E R   S U M M A R Y
--------------------------------
Detail-oriented backend developer focused on reliable APIs.

═════ W O R K   H I S T O R Y ═════
═══════════════════════════════════
Software Engineer Intern at FinGrid Labs (2025)
- Built work history audit endpoints in Python.

★ T E C H N I C A L   S K I L L S ★
Python, PostgreSQL, Docker, Redis

[ S E L E C T E D   P R O J E C T S ]
Distributed Queue Monitor
- Tracked job retries across worker nodes.

E.D.U.C.A.T.I.O.N
-----------------
B.Tech Computer Science, State Engineering Institute (2026)

◆ H O N O R S   &   A W A R D S ◆
Winner, Campus Systems Hackathon 2025
""".strip()

        # 1. standardize_resume_sections
        std = standardize_resume_sections(design_resume)
        self.assertEqual(
            set(std.keys()),
            {"summary", "experience", "skills", "projects", "education", "certifications"},
        )
        self.assertIn("Detail-oriented backend developer", std["summary"])
        self.assertNotIn("FinGrid Labs", std["summary"])
        self.assertIn("FinGrid Labs", std["experience"])
        self.assertNotIn("PostgreSQL", std["experience"])
        self.assertEqual(std["skills"], "Python, PostgreSQL, Docker, Redis")
        self.assertIn("Distributed Queue Monitor", std["projects"])
        self.assertNotIn("State Engineering Institute", std["projects"])
        self.assertIn("State Engineering Institute", std["education"])
        self.assertNotIn("Campus Systems Hackathon", std["education"])
        self.assertIn("Campus Systems Hackathon", std["certifications"])

        # Divider underlines should not pollute section bodies
        for body in std.values():
            self.assertNotIn("═══", body)
            self.assertNotIn("----", body)

        # 2. extract_resume_sections (ATS extractor)
        ats = extract_resume_sections(design_resume)
        self.assertIn("riya.sharma@example.com", ats["contact_info"])
        self.assertIn("FinGrid Labs", ats["experience"])
        self.assertIn("PostgreSQL", ats["skills"])
        self.assertIn("Distributed Queue Monitor", ats["projects"])
        self.assertIn("State Engineering Institute", ats["education"])

        # 3. parse_resume_sections (preview bucket parser)
        parsed = parse_resume_sections(design_resume)
        self.assertEqual(
            parsed["detected_sections"],
            ["summary", "skills", "experience", "education", "projects"],
        )
        self.assertEqual(parsed["warnings"], [])
        self.assertIn("FinGrid Labs", parsed["sections"]["experience"])
        self.assertIn("State Engineering Institute", parsed["sections"]["education"])

        # 4. detect_resume_section_order
        order_info = detect_resume_section_order(design_resume)
        self.assertTrue(order_info["reliable"])
        self.assertEqual(
            order_info["detected_order"],
            ["summary", "experience", "skills", "projects", "education", "achievements"],
        )
        self.assertIn("FinGrid Labs", order_info["section_contents"]["experience"])
        self.assertNotIn("PostgreSQL", order_info["section_contents"]["experience"])

    def test_validator_does_not_flag_decorated_sections_as_missing(self):
        decorated_only_headings = """
Samira Patel
samira.patel@example.com

═══ A C A D E M I C   C R E D E N T I A L S ═══
National Institute of Computing, B.S. (2025)

★ A R E A S   O F   E X P E R T I S E ★
Algorithms, Distributed Systems, Profiling

[ W O R K   H I S T O R Y ]
Systems Trainee at DataBridge Co. (2024)

04. S E L E C T E D   P R O J E C T S
Telemetry Collector in Go
""".strip()

        validator = ResumeSectionValidator()
        report = validator.validate_sections(decorated_only_headings)
        self.assertTrue(report["sections"]["education"]["present"])
        self.assertTrue(report["sections"]["skills"]["present"])
        self.assertTrue(report["sections"]["experience"]["present"])
        self.assertTrue(report["sections"]["projects"]["present"])
        self.assertNotIn("education", report["missing_sections"])
        self.assertNotIn("skills", report["missing_sections"])
        self.assertNotIn("experience", report["missing_sections"])
        self.assertNotIn("projects", report["missing_sections"])


if __name__ == "__main__":
    unittest.main()
