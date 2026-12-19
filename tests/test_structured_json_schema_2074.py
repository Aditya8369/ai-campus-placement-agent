import json
import sys
import types
import unittest
from unittest.mock import patch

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

from agents.coordinator import CoordinatorAgent
from agents.coordinator_schema import (
    AGENT_BLOCK_JSON_SCHEMAS,
    get_coordinator_response_schema,
    validate_coordinator_payload_with_errors,
)
from utils.llm.base import LLMRequest
from utils.llm.gemini_provider import GeminiProvider
from utils.llm.service import extract_json_string, generate_json, use_provider


SAMPLE_RESUME = """
Alex Verma
Email: alex.verma.dev@example.com
Skills: Python, Flask, SQL, Docker, Git
Experience:
Backend Intern at CampusTech (May 2025 - Jul 2025)
- Built REST APIs with Flask and PostgreSQL serving 10k requests/day.
Projects:
Smart Placement Tracker - Python, SQLite, HTML/CSS
"""

SAMPLE_JD = "Hiring Software Engineer with Python, Flask, SQL, Docker, and REST API skills."


def _build_valid_coordinator_dict():
    return {
        "resume_analysis": {
            "summary": "Strong backend fundamentals with Python, Flask, and SQL.",
            "project_feedback": "Good quantifiable REST API project throughput.",
            "experience_feedback": "Relevant backend internship with production database usage.",
            "overall_recommendation": "Highlight Docker containerization in project bullets.",
            "ats_score": 84,
            "strengths": ["Python & Flask proficiency", "SQL optimization"],
            "weaknesses": ["Limited cloud deployment metrics"],
            "missing_skills": ["Kubernetes"],
            "section_wise_feedback": {"projects": "Strong", "experience": "Relevant"},
            "top_3_fixes": ["Quantify database latency gains"],
        },
        "job_match": {
            "match_percentage": 82,
            "matched_skills": ["Python", "Flask", "SQL", "Docker"],
            "missing_skills": ["Kubernetes", "Redis"],
            "required_certifications": [],
            "recommended_improvements": ["Add containerized deployment notes"],
            "top_5_resume_changes": ["Add Kubernetes lab or deployment practice"],
            "hiring_criteria": "Solid backend fundamentals and system design.",
            "recommendation": "Strong shortlist candidate for backend SWE.",
            "match_explanation": "Covers core backend stack well.",
        },
        "skill_gap": [
            {
                "skill": "Redis",
                "priority": "Medium",
                "reason": "Helpful for caching high-throughput API endpoints.",
                "recommended_action": "Add Redis caching to the placement tracker API.",
            }
        ],
        "learning_roadmap": [
            {
                "week": 1,
                "focus": "Caching & Containers",
                "topics": ["Redis data structures", "Docker multi-stage builds"],
                "coding_practice": ["Solve 5 hash map problems"],
                "mini_projects": ["Cache API responses with Redis"],
                "interview_questions": ["How does LRU eviction work?"],
                "revision_tasks": ["Review SQL indexing notes"],
            }
        ],
        "interview_questions": {
            "technical": ["Explain Flask application context vs request context."],
            "behavioral": ["Tell me about debugging a tricky API bug."],
            "hr": ["Why do you want to join Acme?"],
        },
        "overall_recommendation_summary": "Ready for backend interviews after adding Redis caching practice.",
    }


def _make_gemini_response(text: str):
    return types.SimpleNamespace(
        text=text,
        candidates=[
            types.SimpleNamespace(
                finish_reason="STOP",
                content=types.SimpleNamespace(parts=[types.SimpleNamespace(text=text)]),
            )
        ],
        usage_metadata=types.SimpleNamespace(
            prompt_token_count=120,
            candidates_token_count=180,
            total_token_count=300,
        ),
    )


class _StrictMockGeminiClient:
    """Fake google-genai client recording generate_content config and returning canned text."""

    def __init__(self, response_text: str):
        self.response_text = response_text
        self.calls = []
        self.models = self

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        return _make_gemini_response(self.response_text)


def _install_fake_genai_module(config_cls):
    fake_types = types.ModuleType("google.genai.types")
    fake_types.GenerateContentConfig = config_cls

    class HttpOptions:
        def __init__(self, timeout=None):
            self.timeout = timeout

    fake_types.HttpOptions = HttpOptions

    fake_genai = types.ModuleType("google.genai")
    fake_genai.types = fake_types

    fake_google = types.ModuleType("google")
    fake_google.__path__ = []
    fake_google.genai = fake_genai

    return {
        "google": fake_google,
        "google.genai": fake_genai,
        "google.genai.types": fake_types,
    }


class TestCoordinatorSchemaAndExtraction(unittest.TestCase):
    def test_root_coordinator_schema_contains_all_expected_sections(self):
        schema = get_coordinator_response_schema()
        expected_fields = list(AGENT_BLOCK_JSON_SCHEMAS.keys())
        self.assertEqual(schema.get("type"), "object")
        self.assertEqual(sorted(schema.get("required", [])), sorted(expected_fields))
        for field in expected_fields:
            self.assertIn(field, schema["properties"])

    def test_extract_json_string_handles_fenced_and_commentary_with_braces(self):
        raw_payload = {"resume_analysis": {"ats_score": 88}, "notes": "ok"}
        strict_text = json.dumps(raw_payload)
        self.assertEqual(json.loads(extract_json_string(strict_text)), raw_payload)

        fenced_text = (
            "Here is your {draft} evaluation:\n"
            "```json\n"
            f"{json.dumps(raw_payload, indent=2)}\n"
            "```\n"
            "Remember to double-check {metrics}."
        )
        self.assertEqual(json.loads(extract_json_string(fenced_text)), raw_payload)

        prose_wrapped = (
            "Preliminary note {ignore this}: "
            f"{json.dumps(raw_payload)} "
            "Trailing note {also ignore}."
        )
        self.assertEqual(json.loads(extract_json_string(prose_wrapped)), raw_payload)

    def test_validate_coordinator_payload_reports_per_section_schema_errors(self):
        payload = _build_valid_coordinator_dict()
        payload["skill_gap"] = "not-a-list"
        payload["learning_roadmap"] = []
        payload["interview_questions"] = {"hr": [], "technical": [], "behavioral": []}

        sanitized, status, errors = validate_coordinator_payload_with_errors(payload)
        self.assertEqual(status["resume_analysis"], "available")
        self.assertEqual(status["job_match"], "available")
        self.assertEqual(status["overall_recommendation_summary"], "available")

        self.assertEqual(status["skill_gap"], "unavailable")
        self.assertEqual(status["learning_roadmap"], "unavailable")
        self.assertEqual(status["interview_questions"], "unavailable")

        self.assertIn("skill_gap", errors)
        self.assertIn("learning_roadmap", errors)
        self.assertIn("interview_questions", errors)
        self.assertNotIn("resume_analysis", errors)
        self.assertIsInstance(sanitized["skill_gap"], list)
        self.assertIsInstance(sanitized["learning_roadmap"], list)


class TestGeminiStructuredConfigAndFallback(unittest.TestCase):
    def test_gemini_provider_sets_mime_type_and_response_json_schema(self):
        class ModernConfig:
            def __init__(self, **kwargs):
                self.temperature = kwargs.get("temperature")
                self.top_p = kwargs.get("top_p")
                self.system_instruction = kwargs.get("system_instruction")
                self.response_mime_type = kwargs.get("response_mime_type")
                self.response_json_schema = kwargs.get("response_json_schema")
                self.http_options = kwargs.get("http_options")

        schema = get_coordinator_response_schema()
        fake_client = _StrictMockGeminiClient(json.dumps(_build_valid_coordinator_dict()))
        provider = GeminiProvider(client_factory=lambda timeout=None: fake_client)

        with patch.dict(sys.modules, _install_fake_genai_module(ModernConfig)):
            with use_provider(provider):
                parsed = generate_json(
                    system_instruction="Analyze safely.",
                    prompt="Evaluate candidate.",
                    schema_hint=schema,
                    max_retries=0,
                )

        self.assertEqual(parsed["resume_analysis"]["ats_score"], 84)
        self.assertEqual(len(fake_client.calls), 1)
        sent_call = fake_client.calls[0]
        self.assertEqual(sent_call["config"].response_mime_type, "application/json")
        self.assertEqual(sent_call["config"].response_json_schema, schema)
        self.assertNotIn("Expected JSON schema:", sent_call["contents"])

    def test_gemini_provider_falls_back_when_sdk_rejects_response_json_schema(self):
        class ResponseSchemaOnlyConfig:
            def __init__(self, **kwargs):
                if "response_json_schema" in kwargs:
                    raise TypeError("unexpected keyword argument 'response_json_schema'")
                self.response_mime_type = kwargs.get("response_mime_type")
                self.response_schema = kwargs.get("response_schema")
                self.temperature = kwargs.get("temperature")
                self.top_p = kwargs.get("top_p")

        schema = get_coordinator_response_schema()
        provider = GeminiProvider()
        req = LLMRequest(prompt="Evaluate.", system_instruction="Sys.", schema_hint=schema)

        with patch.dict(sys.modules, _install_fake_genai_module(ResponseSchemaOnlyConfig)):
            cfg = provider._build_generate_config(req, json_mode=True)
            prompt_used = provider._prepare_prompt(req, cfg=cfg)

        self.assertEqual(cfg.response_mime_type, "application/json")
        self.assertEqual(cfg.response_schema, schema)
        self.assertEqual(prompt_used, "Evaluate.")

        class MimeOnlyConfig:
            def __init__(self, **kwargs):
                if "response_json_schema" in kwargs or "response_schema" in kwargs:
                    raise TypeError("schema parameters unsupported")
                self.response_mime_type = kwargs.get("response_mime_type")

        with patch.dict(sys.modules, _install_fake_genai_module(MimeOnlyConfig)):
            cfg_mime = provider._build_generate_config(req, json_mode=True)
            prompt_fallback = provider._prepare_prompt(req, cfg=cfg_mime)

        self.assertEqual(cfg_mime.response_mime_type, "application/json")
        self.assertIn("Expected JSON schema:", prompt_fallback)


class TestCoordinatorStrictAndFencedResponses(unittest.TestCase):
    def _run_coordinator_with_raw_text(self, raw_text: str):
        class ModernConfig:
            def __init__(self, **kwargs):
                for k, v in kwargs.items():
                    setattr(self, k, v)

        fake_client = _StrictMockGeminiClient(raw_text)
        provider = GeminiProvider(client_factory=lambda timeout=None: fake_client)
        coordinator = CoordinatorAgent()

        with patch.dict(sys.modules, _install_fake_genai_module(ModernConfig)):
            with use_provider(provider):
                result = coordinator.analyze(
                    resume_text=SAMPLE_RESUME,
                    job_description=SAMPLE_JD,
                    company_name="Acme",
                )
        return result, fake_client.calls

    def test_coordinator_strict_json_response_sets_schema_and_succeeds(self):
        strict_payload = _build_valid_coordinator_dict()
        result, calls = self._run_coordinator_with_raw_text(json.dumps(strict_payload))

        self.assertEqual(len(calls), 1)
        cfg = calls[0]["config"]
        self.assertEqual(cfg.response_mime_type, "application/json")
        self.assertEqual(cfg.response_json_schema, get_coordinator_response_schema())
        self.assertEqual(result["resume_analysis"]["ats_score"], 84)
        self.assertEqual(result["job_match"]["match_percentage"], 82)
        for field in AGENT_BLOCK_JSON_SCHEMAS:
            self.assertEqual(result["section_status"][field], "available")

    def test_coordinator_fenced_response_with_commentary_falls_back_safely(self):
        strict_payload = _build_valid_coordinator_dict()
        fenced_response = (
            "Sure! Here is the structured analysis {preview}:\n"
            "```json\n"
            f"{json.dumps(strict_payload, indent=2)}\n"
            "```\n"
            "Let me know if you need another pass {optional}."
        )
        result, calls = self._run_coordinator_with_raw_text(fenced_response)

        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["config"].response_mime_type, "application/json")
        self.assertEqual(result["resume_analysis"]["ats_score"], 84)
        self.assertEqual(result["skill_gap"][0]["skill"], "Redis")
        for field in AGENT_BLOCK_JSON_SCHEMAS:
            self.assertEqual(result["section_status"][field], "available")

    def test_coordinator_preserves_per_section_schema_errors_alongside_pipeline_errors(self):
        partial_payload = _build_valid_coordinator_dict()
        partial_payload["skill_gap"] = "bad-type"
        partial_payload["learning_roadmap"] = []

        class ModernConfig:
            def __init__(self, **kwargs):
                for k, v in kwargs.items():
                    setattr(self, k, v)

        fake_client = _StrictMockGeminiClient(json.dumps(partial_payload))
        provider = GeminiProvider(client_factory=lambda timeout=None: fake_client)
        coordinator = CoordinatorAgent()

        fake_pipeline_result = types.SimpleNamespace(
            sections={},
            section_errors={"ats_breakdown": "Simulated ATS analyzer failure"},
            warnings=[],
        )

        with patch.dict(sys.modules, _install_fake_genai_module(ModernConfig)):
            with use_provider(provider):
                with patch.object(
                    coordinator.analyzer_pipeline,
                    "run",
                    return_value=fake_pipeline_result,
                ):
                    result = coordinator.analyze(
                        resume_text=SAMPLE_RESUME,
                        job_description=SAMPLE_JD,
                        company_name="Acme",
                    )

        self.assertEqual(result["section_status"]["resume_analysis"], "available")
        self.assertEqual(result["section_status"]["skill_gap"], "unavailable")
        self.assertEqual(result["section_status"]["learning_roadmap"], "unavailable")
        self.assertIn("skill_gap", result["section_errors"])
        self.assertIn("learning_roadmap", result["section_errors"])
        self.assertIn("ats_breakdown", result["section_errors"])


if __name__ == "__main__":
    unittest.main()
