"""
Offline tests for ordered model list configuration and fallback after exhausted
retryable errors (#2076).
"""

import importlib.machinery
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.__spec__ = importlib.machinery.ModuleSpec("dotenv", None)
    dotenv_stub.load_dotenv = lambda *args, **kwargs: None
    sys.modules["dotenv"] = dotenv_stub

try:
    import flask as _flask  # noqa: F401
except ImportError:
    flask_stub = types.ModuleType("flask")
    flask_stub.__spec__ = importlib.machinery.ModuleSpec("flask", None)
    flask_stub.has_request_context = lambda: False
    flask_stub.session = {}
    flask_stub.g = types.SimpleNamespace()
    flask_stub.request = types.SimpleNamespace(headers={}, args={}, path="/", remote_addr="127.0.0.1")
    sys.modules["flask"] = flask_stub

try:
    import PyPDF2 as _pypdf2  # noqa: F401
except ImportError:
    pypdf2_mod = types.ModuleType("PyPDF2")
    pypdf2_mod.__spec__ = importlib.machinery.ModuleSpec("PyPDF2", None)
    pypdf2_mod.__path__ = []
    pypdf2_mod.PdfReader = object
    pypdf2_mod.PdfWriter = object
    pypdf2_errors = types.ModuleType("PyPDF2.errors")
    pypdf2_errors.__spec__ = importlib.machinery.ModuleSpec("PyPDF2.errors", None)
    pypdf2_errors.PdfReadError = Exception
    pypdf2_errors.FileNotDecryptedError = Exception
    pypdf2_errors.DependencyError = Exception
    pypdf2_mod.errors = pypdf2_errors
    sys.modules["PyPDF2"] = pypdf2_mod
    sys.modules["PyPDF2.errors"] = pypdf2_errors

try:
    import pydantic as _pydantic  # noqa: F401
except ImportError:
    pyd_mod = types.ModuleType("pydantic")
    pyd_mod.__spec__ = importlib.machinery.ModuleSpec("pydantic", None)

    class _BaseModel:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

        @classmethod
        def model_validate(cls, data):
            if isinstance(data, dict):
                return cls(**data)
            return cls()

        def model_dump(self):
            return dict(self.__dict__)

    class _ValidationError(Exception):
        pass

    pyd_mod.BaseModel = _BaseModel
    pyd_mod.Field = lambda default=None, **kwargs: default
    pyd_mod.ValidationError = _ValidationError
    pyd_mod.field_validator = lambda *args, **kwargs: (lambda fn: fn)
    sys.modules["pydantic"] = pyd_mod

import config  # noqa: E402
from agents.coordinator import CoordinatorAgent  # noqa: E402
from utils import gemini  # noqa: E402
from utils.analysis_provenance import extract_result_provenance  # noqa: E402
from utils.llm.errors import (  # noqa: E402
    AIAnalysisError,
    AIAuthError,
    AIBadRequestError,
    AIBlockedResponseError,
    AIRateLimitError,
    AIServiceUnavailableError,
)
from utils.llm.fake_provider import FakeLLMProvider  # noqa: E402
from utils.llm.gemini_provider import GeminiProvider  # noqa: E402
from utils.llm.service import (  # noqa: E402
    get_configured_model_list,
    parse_model_list,
    use_provider,
)


class _FakeHttpError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.status_code = code


class _FakeResponse:
    def __init__(self, text: str):
        self.text = text
        self.usage_metadata = types.SimpleNamespace(
            prompt_token_count=20,
            candidates_token_count=15,
            total_token_count=35,
        )


class _ModelRoutingGeminiClient:
    """Mock Google GenAI client that tracks per-model invocations and executes outcomes per model."""

    def __init__(self, outcomes_by_model):
        self.outcomes_by_model = {k: list(v) for k, v in outcomes_by_model.items()}
        self.invoked_models = []
        self.models = self

    def generate_content(self, model=None, contents=None, config=None):
        self.invoked_models.append(model)
        queue = self.outcomes_by_model.get(model, [])
        if not queue:
            raise AssertionError(f"Unexpected call for model={model!r}")
        outcome = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(outcome, Exception):
            raise outcome
        return _FakeResponse(outcome)


class TestOrderedModelFallback2076(unittest.TestCase):
    def setUp(self):
        self._saved_key = getattr(config, "GEMINI_API_KEY", "")
        self._saved_model = getattr(config, "GEMINI_MODEL", "gemini-2.5-flash")
        self._saved_models = getattr(config, "GEMINI_MODELS", "")
        self._saved_model_list = getattr(config, "GEMINI_MODEL_LIST", "")
        self._saved_fallbacks = getattr(config, "GEMINI_FALLBACK_MODELS", "")
        config.GEMINI_API_KEY = "AIzaSyTestFakeKeyValue1234567890ABCDEFG"

    def tearDown(self):
        config.GEMINI_API_KEY = self._saved_key
        config.GEMINI_MODEL = self._saved_model
        config.GEMINI_MODELS = self._saved_models
        config.GEMINI_MODEL_LIST = self._saved_model_list
        config.GEMINI_FALLBACK_MODELS = self._saved_fallbacks

    def test_parse_and_resolve_ordered_model_list_from_env(self):
        self.assertEqual(
            parse_model_list("gemini-2.5-pro, gemini-2.5-flash , gemini-2.5-flash-lite, gemini-2.5-flash"),
            ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.5-flash-lite"],
        )

        with patch.dict(
            os.environ,
            {"GEMINI_MODELS": "gemini-2.5-pro, gemini-2.5-flash, gemini-2.5-flash-lite"},
            clear=False,
        ):
            resolved = get_configured_model_list(provider=GeminiProvider())
            self.assertEqual(
                resolved,
                ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.5-flash-lite"],
            )

        with patch.dict(
            os.environ,
            {"GEMINI_MODELS": "", "GEMINI_MODEL_LIST": "gemini-2.5-flash,gemini-2.0-flash-lite"},
            clear=False,
        ):
            self.assertEqual(
                get_configured_model_list(provider=GeminiProvider()),
                ["gemini-2.5-flash", "gemini-2.0-flash-lite"],
            )

        with patch.dict(
            os.environ,
            {
                "GEMINI_MODELS": "",
                "GEMINI_MODEL_LIST": "",
                "GEMINI_MODEL": "gemini-2.5-flash",
                "GEMINI_FALLBACK_MODELS": "gemini-2.5-flash-lite,gemini-2.0-flash",
            },
            clear=False,
        ):
            self.assertEqual(
                get_configured_model_list(provider=GeminiProvider()),
                ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"],
            )

    def test_falls_back_to_second_model_only_after_primary_exhausts_retryable_attempts(self):
        err_503 = _FakeHttpError(503, "503 Service Unavailable")
        err_429 = _FakeHttpError(429, "429 Too Many Requests")
        client = _ModelRoutingGeminiClient(
            {
                "gemini-2.5-flash": [err_503, err_429, err_503],
                "gemini-2.5-flash-lite": ['{"ats_score": 81, "summary": "Fallback succeeded"}'],
            }
        )
        delays = []

        with patch.dict(
            os.environ,
            {"GEMINI_MODELS": "gemini-2.5-flash,gemini-2.5-flash-lite"},
            clear=False,
        ), patch.object(gemini, "get_gemini_client", return_value=client), patch(
            "utils.llm.service.get_provider", return_value=GeminiProvider()
        ):
            result = gemini.generate_json_response(
                system_instruction="Return JSON",
                prompt="Evaluate candidate",
                initial_delay=0.25,
                backoff_factor=2.0,
                max_delay=5.0,
                jitter=False,
                _sleep_fn=delays.append,
            )

        self.assertEqual(result, {"ats_score": 81, "summary": "Fallback succeeded"})
        # Primary retried full 3 attempts before switching once to secondary
        self.assertEqual(
            client.invoked_models,
            [
                "gemini-2.5-flash",
                "gemini-2.5-flash",
                "gemini-2.5-flash",
                "gemini-2.5-flash-lite",
            ],
        )
        self.assertEqual(delays, [0.25, 0.5])
        self.assertEqual(gemini.get_last_used_model(), "gemini-2.5-flash-lite")

        info = gemini.get_last_generation_info()
        self.assertEqual(info["model_name"], "gemini-2.5-flash-lite")
        self.assertEqual(info["primary_model"], "gemini-2.5-flash")
        self.assertTrue(info["fallback_used"])
        self.assertEqual(info["models_tried"], ["gemini-2.5-flash", "gemini-2.5-flash-lite"])

    def test_text_response_reports_fallback_model_when_primary_exhausts_retries(self):
        fake = FakeLLMProvider(
            responder=lambda req: (
                (_ for _ in ()).throw(AIRateLimitError("429 busy"))
                if req.model == "gemini-2.5-pro"
                else "Concise guidance from lighter fallback model."
            )
        )
        delays = []

        with patch.dict(
            os.environ,
            {"GEMINI_MODELS": "gemini-2.5-pro,gemini-2.5-flash-lite"},
            clear=False,
        ), use_provider(fake):
            resp = gemini.generate_text_response(
                system_instruction="Help student",
                prompt="Give interview tip",
                max_attempts=3,
                initial_delay=0.1,
                jitter=False,
                _sleep_fn=delays.append,
            )

        self.assertEqual(resp.text, "Concise guidance from lighter fallback model.")
        self.assertEqual(resp.model, "gemini-2.5-flash-lite")
        self.assertEqual(
            [c["model"] for c in fake.calls],
            [
                "gemini-2.5-pro",
                "gemini-2.5-pro",
                "gemini-2.5-pro",
                "gemini-2.5-flash-lite",
            ],
        )
        self.assertEqual(delays, [0.1, 0.2])

    def test_fallback_not_used_when_primary_recovers_within_retry_limit(self):
        err_503 = _FakeHttpError(503, "503 transient")
        client = _ModelRoutingGeminiClient(
            {
                "gemini-2.5-flash": [err_503, '{"ok": true}'],
                "gemini-2.5-flash-lite": ['{"ok": "should_not_use_fallback"}'],
            }
        )
        delays = []

        with patch.dict(
            os.environ,
            {"GEMINI_MODELS": "gemini-2.5-flash,gemini-2.5-flash-lite"},
            clear=False,
        ), patch.object(gemini, "get_gemini_client", return_value=client), patch(
            "utils.llm.service.get_provider", return_value=GeminiProvider()
        ):
            out = gemini.generate_json_response(
                system_instruction="Return JSON",
                prompt="Test primary recovery",
                initial_delay=0.1,
                jitter=False,
                _sleep_fn=delays.append,
            )

        self.assertEqual(out, {"ok": True})
        self.assertEqual(client.invoked_models, ["gemini-2.5-flash", "gemini-2.5-flash"])
        self.assertEqual(gemini.get_last_used_model(), "gemini-2.5-flash")
        self.assertFalse(gemini.get_last_generation_info()["fallback_used"])

    def test_fallback_not_used_for_non_retryable_errors(self):
        for non_retryable in (
            _FakeHttpError(400, "400 Bad Request"),
            _FakeHttpError(401, "401 Unauthorized"),
            AIBlockedResponseError(block_reason="SAFETY"),
            AIServiceUnavailableError("permanent 502", retryable=False),
        ):
            with self.subTest(error=type(non_retryable).__name__):
                client = _ModelRoutingGeminiClient(
                    {
                        "gemini-2.5-flash": [non_retryable],
                        "gemini-2.5-flash-lite": ['{"ok": "should_not_fallback"}'],
                    }
                )
                delays = []

                with patch.dict(
                    os.environ,
                    {"GEMINI_MODELS": "gemini-2.5-flash,gemini-2.5-flash-lite"},
                    clear=False,
                ), patch.object(gemini, "get_gemini_client", return_value=client), patch(
                    "utils.llm.service.get_provider", return_value=GeminiProvider()
                ):
                    with self.assertRaises(AIAnalysisError):
                        gemini.generate_json_response(
                            system_instruction="Return JSON",
                            prompt="Test permanent error",
                            _sleep_fn=delays.append,
                        )

                self.assertEqual(client.invoked_models, ["gemini-2.5-flash"])
                self.assertEqual(delays, [])

    def test_all_models_exhausted_raises_friendly_error_without_traceback(self):
        err_429 = _FakeHttpError(429, "429 quota")
        client = _ModelRoutingGeminiClient(
            {
                "gemini-2.5-flash": [err_429, err_429],
                "gemini-2.5-flash-lite": [err_429, err_429],
            }
        )
        delays = []

        with patch.dict(
            os.environ,
            {"GEMINI_MODELS": "gemini-2.5-flash,gemini-2.5-flash-lite"},
            clear=False,
        ), patch.object(gemini, "get_gemini_client", return_value=client), patch(
            "utils.llm.service.get_provider", return_value=GeminiProvider()
        ):
            with self.assertRaises(AIAnalysisError) as ctx:
                gemini.generate_json_response(
                    system_instruction="Return JSON",
                    prompt="Test exhaustion",
                    max_attempts=2,
                    initial_delay=0.1,
                    jitter=False,
                    _sleep_fn=delays.append,
                )

        self.assertEqual(
            client.invoked_models,
            [
                "gemini-2.5-flash",
                "gemini-2.5-flash",
                "gemini-2.5-flash-lite",
                "gemini-2.5-flash-lite",
            ],
        )
        self.assertNotIn("Traceback", ctx.exception.user_friendly_message)
        self.assertIsNone(gemini.get_last_used_model())

    def test_coordinator_analysis_result_records_fallback_model_name(self):
        valid_analysis_json = (
            '{"resume_analysis":{"ats_score":82,"summary":"Solid Python skills",'
            '"strengths":["Python"],"weaknesses":["Docker"],'
            '"grammar_suggestions":[],"formatting_suggestions":[],'
            '"project_feedback":"Good projects","experience_feedback":"Clear impact",'
            '"missing_skills":["Docker"],"overall_recommendation":"Practice Docker"},'
            '"job_match":{"match_percentage":78,"matched_skills":["Python"],'
            '"missing_skills":["Docker"],"required_certifications":[],'
            '"recommended_improvements":["Containerize app"],"top_5_resume_changes":[]},'
            '"skill_gap":[{"skill":"Docker","importance":"High","difficulty":"Medium",'
            '"learning_time":"1 week","learning_resource":"Docker Docs",'
            '"project_suggestion":"Containerize API","priority":"High"}],'
            '"learning_roadmap":[{"week":"Week 1","topics":["Docker"],'
            '"coding_practice":["Arrays"],"mini_projects":["API Container"],'
            '"interview_questions":["What is a container?"],"revision_tasks":["Review basics"]}],'
            '"interview_questions":{"hr":["Why us?"],"technical":["Explain REST"],"behavioral":["Describe a bug"]},'
            '"overall_recommendation_summary":"Candidate shows strong Python foundations."}'
        )
        err_503 = _FakeHttpError(503, "503 primary overloaded")
        client = _ModelRoutingGeminiClient(
            {
                "gemini-2.5-flash": [err_503, err_503, err_503],
                "gemini-2.5-flash-lite": [valid_analysis_json],
            }
        )

        coordinator = CoordinatorAgent()
        with patch.dict(
            os.environ,
            {
                "GEMINI_MODELS": "gemini-2.5-flash,gemini-2.5-flash-lite",
                "GEMINI_RETRY_INITIAL_DELAY": "0.01",
                "GEMINI_RETRY_JITTER": "false",
            },
            clear=False,
        ), patch.object(config, "GEMINI_RETRY_INITIAL_DELAY", 0.01), patch.object(
            config, "GEMINI_RETRY_JITTER", False
        ), patch.object(gemini, "get_gemini_client", return_value=client), patch(
            "utils.llm.service.get_provider", return_value=GeminiProvider()
        ), patch("time.sleep", return_value=None):
            result = coordinator.analyze(
                resume_text="Jane Doe\nSkills: Python, Flask, SQL\nProjects: Built REST APIs with Flask.",
                job_description="Backend Engineer requiring Python and Docker.",
                company_name="Acme Corp",
            )

        self.assertEqual(
            client.invoked_models,
            [
                "gemini-2.5-flash",
                "gemini-2.5-flash",
                "gemini-2.5-flash",
                "gemini-2.5-flash-lite",
            ],
        )
        self.assertEqual(result["model_name"], "gemini-2.5-flash-lite")
        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["primary_model"], "gemini-2.5-flash")

        prov = extract_result_provenance({"results": result})
        self.assertEqual(prov["model_name"], "gemini-2.5-flash-lite")
        self.assertTrue(prov["fallback_used"])
        self.assertEqual(prov["primary_model"], "gemini-2.5-flash")

    def test_env_example_and_readme_document_ordered_model_list(self):
        env_example = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn("GEMINI_MODELS=", env_example)
        self.assertIn("GEMINI_MODELS=", readme)
        self.assertIn("retryable errors", readme.lower())


if __name__ == "__main__":
    unittest.main()
