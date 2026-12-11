import ast
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _ensure_config_and_agent_deps():
    """Allow importing config/prompts/agents cleanly even in minimal offline test envs."""
    if "dotenv" not in sys.modules:
        try:
            import dotenv  # noqa: F401
        except ImportError:
            sys.modules["dotenv"] = types.SimpleNamespace(load_dotenv=lambda *a, **kw: None)

    try:
        import prompts  # noqa: F401
    except Exception:
        prompt_mod = types.ModuleType("prompts")

        class _RenderedPrompt:
            def __init__(self, name: str, **kwargs):
                self.name = name
                self.version = "1.0.0"
                self.system_instruction = "System instruction"
                joined = "\n".join(f"{k}={v}" for k, v in kwargs.items())
                self.user_prompt = f"[{name}]\n{joined}"

        prompt_mod.RenderedPrompt = _RenderedPrompt
        prompt_mod.render_prompt = lambda name, **kwargs: _RenderedPrompt(name, **kwargs)
        prompt_mod.get_prompt_version = lambda name: "1.0.0"
        sys.modules["prompts"] = prompt_mod

    try:
        from utils import gemini  # noqa: F401
    except Exception:
        gemini_mod = types.ModuleType("utils.gemini")
        gemini_mod.generate_json_response = lambda **kwargs: {}
        gemini_mod.generate_structured_json = lambda **kwargs: {}
        gemini_mod.stream_json_response_sections = lambda **kwargs: iter([])
        gemini_mod.is_ai_configured = lambda: True
        gemini_mod.format_ai_error_for_user = lambda err: str(err)
        sys.modules["utils.gemini"] = gemini_mod


_ensure_config_and_agent_deps()

import config  # noqa: E402
from utils.pii_redactor import (  # noqa: E402
    PLACEHOLDER_ADDRESS,
    PLACEHOLDER_EMAIL,
    PLACEHOLDER_PHONE,
    detect_pii,
    extract_original_contact_details,
    is_pii_redaction_enabled,
    redact_pii,
)
from utils.section_retry import _render_section_prompt  # noqa: E402

try:
    import flask  # noqa: F401

    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

try:
    from reportlab.platypus import Paragraph, SimpleDocTemplate  # noqa: F401
    from utils.report_generator import generate_pdf_report  # noqa: E402

    HAS_REPORTLAB = True
except ImportError:
    generate_pdf_report = None
    SimpleDocTemplate = None
    Paragraph = None
    HAS_REPORTLAB = False


SAMPLE_RESUME_INTL = """Priya Nair | 221B Baker Street, London NW1 6XE | priya.nair+uk@example.co.uk
Mobile: +44 7911 123456 | Office DE: +49 30 12345678 | India: +91 98765 43210
Alternate: 0044 20 7946 0958

EXPERIENCE
Senior Software Engineer - Acme Systems (2020 - 2024)
- Built Python 3.11 and PostgreSQL APIs serving 99.95% uptime.
"""


class TestEmailPhoneAddressMaskingFormats(unittest.TestCase):
    def test_masks_international_and_domestic_phone_formats(self):
        intl_numbers = [
            "+44 7911 123456",
            "+44 7911123456",
            "+44 (0) 20 7946 0958",
            "+49 30 12345678",
            "+49 (0) 30 1234567",
            "+81 3-1234-5678",
            "+65 91234567",
            "+971 50 1234567",
            "+86 13800138000",
            "+1 (555) 234-5678",
            "+1-800-5551234",
            "+91 98765 43210",
            "0044 20 7946 0958",
            "0049 30 12345678",
            "020 7946 0958",
            "07911 123456",
        ]
        for num in intl_numbers:
            with self.subTest(phone=num):
                masked = redact_pii(f"Contact phone: {num}", enabled=True)
                self.assertNotIn(num, masked)
                self.assertIn(PLACEHOLDER_PHONE, masked)

    def test_masks_emails_and_street_addresses_including_inline_headers(self):
        cases = [
            "jane.doe+jobs@subdomain.stanford.edu",
            "Address: 123 Main Street, Apt 4B, Austin, TX 78701",
            "Flat 402, Sunshine Apartments, MG Road, Bangalore - 560038",
            "Pin Code: 560001",
            "P.O. Box 4589, Seattle, WA 98104",
        ]
        for snippet in cases:
            with self.subTest(snippet=snippet):
                masked = redact_pii(snippet, enabled=True)
                self.assertTrue(
                    PLACEHOLDER_EMAIL in masked or PLACEHOLDER_ADDRESS in masked,
                    f"Expected email or address placeholder in: {masked!r}",
                )

        header = "Priya Nair | 221B Baker Street, London NW1 6XE | priya.nair+uk@example.co.uk"
        masked_header = redact_pii(header, enabled=True)
        self.assertIn("Priya Nair", masked_header)
        self.assertNotIn("221B Baker Street", masked_header)
        self.assertNotIn("priya.nair+uk@example.co.uk", masked_header)
        self.assertIn(PLACEHOLDER_ADDRESS, masked_header)
        self.assertIn(PLACEHOLDER_EMAIL, masked_header)

    def test_non_pii_technical_numbers_and_years_remain_unmasked(self):
        clean = (
            "Experience: Backend Engineer (2019 - 2024)\n"
            "Education: B.Tech CS, CGPA 8.9/10.0\n"
            "Skills: Python 3.12, HTTP/2, Kubernetes 1.29, 99.9% uptime."
        )
        self.assertEqual(redact_pii(clean, enabled=True), clean)


class TestConfigFlagControlsPromptMasking(unittest.TestCase):
    def test_config_flag_exists_and_controls_prompt_construction(self):
        self.assertTrue(hasattr(config, "ENABLE_PII_REDACTION"))

        with patch.object(config, "ENABLE_PII_REDACTION", True):
            self.assertTrue(is_pii_redaction_enabled())
            prompt_on = _render_section_prompt(
                "skill_gaps",
                SAMPLE_RESUME_INTL,
                "Reach hiring@acme.io at +49 30 12345678, 742 Evergreen Terrace, Springfield",
                "Acme",
                "SDE",
            ).user_prompt
            self.assertNotIn("priya.nair+uk@example.co.uk", prompt_on)
            self.assertNotIn("+49 30 12345678", prompt_on)
            self.assertNotIn("221B Baker Street", prompt_on)
            self.assertNotIn("hiring@acme.io", prompt_on)
            self.assertIn(PLACEHOLDER_EMAIL, prompt_on)
            self.assertIn(PLACEHOLDER_PHONE, prompt_on)
            self.assertIn(PLACEHOLDER_ADDRESS, prompt_on)

        with patch.object(config, "ENABLE_PII_REDACTION", False):
            self.assertFalse(is_pii_redaction_enabled())
            prompt_off = _render_section_prompt(
                "skill_gaps",
                SAMPLE_RESUME_INTL,
                "JD",
                "Acme",
                "SDE",
            ).user_prompt
            self.assertIn("priya.nair+uk@example.co.uk", prompt_off)
            self.assertIn("+49 30 12345678", prompt_off)
            self.assertIn("221B Baker Street", prompt_off)

    def test_bullet_agent_masks_contact_details_before_building_prompt(self):
        from agents.bullet_agent import BulletOptimizerAgent

        agent = BulletOptimizerAgent()
        captured_prompts = []

        def _fake_generate(**kwargs):
            captured_prompts.append(kwargs.get("prompt", ""))
            return {
                "rewrites": [
                    {"flavor_id": "metric", "rewritten_bullet": "Improved backend API latency by 40%."},
                    {"flavor_id": "technical", "rewritten_bullet": "Architected async PostgreSQL pipeline."},
                    {"flavor_id": "leadership", "rewritten_bullet": "Delivered resilient production services."},
                ]
            }

        with patch.object(config, "ENABLE_PII_REDACTION", True), \
             patch("agents.bullet_agent.is_ai_configured", return_value=True), \
             patch("agents.bullet_agent.generate_json_response", side_effect=_fake_generate):
            agent.optimize_bullet(
                "Optimized APIs (contact +49 30 12345678 / dev@example.org) at 221B Baker Street.",
                company_name="Acme",
                role_target="SDE",
            )

        self.assertEqual(len(captured_prompts), 1)
        sent = captured_prompts[0]
        self.assertNotIn("+49 30 12345678", sent)
        self.assertNotIn("dev@example.org", sent)
        self.assertNotIn("221B Baker Street", sent)
        self.assertIn(PLACEHOLDER_EMAIL, sent)
        self.assertIn(PLACEHOLDER_PHONE, sent)
        self.assertIn(PLACEHOLDER_ADDRESS, sent)

    @unittest.skipUnless(HAS_FLASK, "Flask not installed locally")
    def test_coordinator_agent_masks_before_building_prompt(self):
        from agents.coordinator import CoordinatorAgent

        coordinator = CoordinatorAgent()
        captured_prompts = []

        def _fake_generate(**kwargs):
            captured_prompts.append(kwargs.get("prompt", ""))
            return {
                "resume_analysis": {"ats_score": 80, "summary": "Strong backend profile"},
                "job_match": {"match_percentage": 82, "matched_skills": ["Python"], "missing_skills": []},
                "skill_gap": [],
                "learning_roadmap": [],
                "interview_questions": {"technical_questions": [], "hr_questions": [], "behavioral_questions": []},
                "overall_recommendation_summary": "Good match.",
            }

        with patch.object(config, "ENABLE_PII_REDACTION", True), \
             patch("agents.coordinator.generate_json_response", side_effect=_fake_generate):
            coordinator.analyze(
                resume_text=SAMPLE_RESUME_INTL,
                job_description="Hiring SWE. Contact +44 7911 123456.",
                company_name="Acme",
            )

        self.assertEqual(len(captured_prompts), 1)
        sent = captured_prompts[0]
        self.assertNotIn("priya.nair+uk@example.co.uk", sent)
        self.assertNotIn("+49 30 12345678", sent)
        self.assertNotIn("+44 7911 123456", sent)
        self.assertNotIn("221B Baker Street", sent)
        self.assertIn(PLACEHOLDER_EMAIL, sent)
        self.assertIn(PLACEHOLDER_PHONE, sent)
        self.assertIn(PLACEHOLDER_ADDRESS, sent)


class TestOriginalDataPreservedLocallyAndInPdf(unittest.TestCase):
    def test_extract_original_contact_details_preserves_unmasked_info(self):
        stored_analysis = {
            "id": "ana-1507",
            "company_name": "Acme",
            "results": {
                "extracted_resume_text": SAMPLE_RESUME_INTL,
                "resume_analysis": {"ats_score": 84, "summary": "Clean evaluation"},
                "job_match": {"match_percentage": 80},
            },
        }
        contacts = extract_original_contact_details(stored_analysis)
        self.assertIn("priya.nair+uk@example.co.uk", contacts["emails"])
        self.assertTrue(any("+49 30 12345678" in p for p in contacts["phones"]))
        self.assertTrue(any("221B Baker Street" in a for a in contacts["addresses"]))

    def test_report_generator_wires_original_contact_preservation(self):
        rg_src = (REPO_ROOT / "utils/report_generator.py").read_text(encoding="utf-8")
        self.assertIn("extract_original_contact_details", rg_src)
        routes_src = (REPO_ROOT / "routes/analysis.py").read_text(encoding="utf-8")
        self.assertIn('analysis_payload["extracted_resume_text"] = extracted_resume_text', routes_src)

    @unittest.skipUnless(HAS_REPORTLAB, "ReportLab not installed locally")
    def test_generated_pdf_contains_original_contact_details_when_reportlab_available(self):
        import tempfile

        stored_analysis = {
            "id": "ana-pdf-1507",
            "company_name": "Acme",
            "target_role": "Software Engineer",
            "results": {
                "extracted_resume_text": SAMPLE_RESUME_INTL,
                "resume_analysis": {"ats_score": 84, "summary": "Strong backend profile"},
                "job_match": {"match_percentage": 80, "matched_skills": ["Python"], "missing_skills": []},
                "skill_gap": [],
                "learning_roadmap": [],
                "interview_questions": {},
                "overall_recommendation_summary": "Ready",
            },
        }
        rendered_texts = []
        orig_build = SimpleDocTemplate.build

        def _spy_build(doc_self, flowables, *args, **kwargs):
            for fl in flowables:
                if isinstance(fl, Paragraph):
                    rendered_texts.append(fl.text)
            return orig_build(doc_self, flowables, *args, **kwargs)

        with tempfile.TemporaryDirectory() as tmpdir, \
             patch.object(SimpleDocTemplate, "build", new=_spy_build):
            out_pdf = Path(tmpdir) / "report.pdf"
            generate_pdf_report(stored_analysis, str(out_pdf))
            self.assertTrue(out_pdf.exists() and out_pdf.stat().st_size > 500)

        joined_pdf_story = "\n".join(rendered_texts)
        self.assertIn("priya.nair+uk@example.co.uk", joined_pdf_story)
        self.assertTrue(any(p in joined_pdf_story for p in ("+44 7911 123456", "+49 30 12345678", "+91 98765 43210")))
        self.assertIn("221B Baker Street", joined_pdf_story)


if __name__ == "__main__":
    unittest.main()
