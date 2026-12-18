"""Tests verifying blocked and empty Gemini response detection before reading .text (#1987)."""

import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Minimal stubs only when running under stripped system Python without Flask/dotenv
try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

try:
    import flask as _flask  # noqa: F401
except ImportError:
    flask_stub = types.ModuleType("flask")
    flask_stub.request = types.SimpleNamespace(remote_addr="127.0.0.1", path="/")
    flask_stub.jsonify = lambda *a, **kw: (a, kw)
    flask_stub.flash = lambda *a, **kw: None
    flask_stub.redirect = lambda *a, **kw: None
    flask_stub.url_for = lambda *a, **kw: "/"
    flask_stub.make_response = lambda *a, **kw: None
    flask_stub.render_template = lambda *a, **kw: ""
    flask_stub.session = {}
    flask_stub.current_app = types.SimpleNamespace(config={})
    sys.modules["flask"] = flask_stub

try:
    import flask_limiter as _fl  # noqa: F401
except ImportError:
    fl_stub = types.ModuleType("flask_limiter")

    class _DummyLimiter:
        def __init__(self, *a, **kw):
            pass

        def limit(self, *a, **kw):
            return lambda fn: fn

        def exempt(self, fn):
            return fn

        def init_app(self, app):
            pass

    fl_stub.Limiter = _DummyLimiter
    sys.modules["flask_limiter"] = fl_stub
    fl_util_stub = types.ModuleType("flask_limiter.util")
    fl_util_stub.get_remote_address = lambda: "127.0.0.1"
    sys.modules["flask_limiter.util"] = fl_util_stub

try:
    import google.genai as _genai  # noqa: F401
except ImportError:
    google_pkg = sys.modules.get("google") or types.ModuleType("google")
    genai_mod = types.ModuleType("google.genai")
    types_mod = types.ModuleType("google.genai.types")
    errors_mod = types.ModuleType("google.genai.errors")

    class _HttpOptions:
        def __init__(self, timeout=None, **kwargs):
            self.timeout = timeout

    class _GenerateContentConfig:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    class _APIError(Exception):
        def __init__(self, code=None, response_json=None, response=None, message=""):
            super().__init__(message or str(response_json or code))
            self.code = code
            self.response_json = response_json
            self.response = response

    types_mod.HttpOptions = _HttpOptions
    types_mod.GenerateContentConfig = _GenerateContentConfig
    errors_mod.APIError = _APIError
    genai_mod.types = types_mod
    genai_mod.errors = errors_mod
    genai_mod.Client = lambda *a, **kw: None
    google_pkg.genai = genai_mod
    sys.modules["google"] = google_pkg
    sys.modules["google.genai"] = genai_mod
    sys.modules["google.genai.types"] = types_mod
    sys.modules["google.genai.errors"] = errors_mod

import config  # noqa: E402
from utils import gemini as gemini_mod  # noqa: E402
from utils.cold_outreach_service import _polish_with_ai  # noqa: E402
from utils.llm.errors import (  # noqa: E402
    AIBlockedResponseError,
    AIEmptyResponseError,
    AIResponseFormatError,
    format_ai_error_for_user,
)
from utils.llm.gemini_provider import GeminiProvider, extract_gemini_response_text  # noqa: E402
from utils.llm.service import use_provider  # noqa: E402


class _ExplodingTextResponse:
    """Simulates a google-genai response whose `.text` property raises ValueError if read."""

    def __init__(self, *, candidates=None, prompt_feedback=None, usage_metadata=None):
        self.candidates = candidates
        self.prompt_feedback = prompt_feedback
        self.usage_metadata = usage_metadata
        self.text_accessed = False

    @property
    def text(self):
        self.text_accessed = True
        raise ValueError("Cannot access response.text when response has no valid candidates")


def _make_candidate(*, text=None, finish_reason="STOP", parts=None):
    if parts is None:
        parts = [] if text is None else [types.SimpleNamespace(text=text)]
    return types.SimpleNamespace(
        finish_reason=finish_reason,
        content=types.SimpleNamespace(parts=parts),
    )


def _mock_client_returning(response_obj):
    models = types.SimpleNamespace(
        generate_content=lambda **kwargs: response_obj,
        generate_content_stream=lambda **kwargs: iter([response_obj]),
    )
    return types.SimpleNamespace(models=models)


class TestGeminiBlockedAndEmptyResponses1987(unittest.TestCase):
    def setUp(self):
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._db_patch = patch.object(config, "DATABASE_PATH", Path(self._tmp_dir.name) / "blocked_test.db")
        self._db_patch.start()

    def tearDown(self):
        self._db_patch.stop()
        self._tmp_dir.cleanup()

    def test_prompt_feedback_blocked_detected_before_reading_text_and_logs_without_resume(self):
        sentinel_resume = "CANDIDATE_PRIVATE_RESUME_TOKEN_9911"
        blocked_resp = _ExplodingTextResponse(
            candidates=[],
            prompt_feedback=types.SimpleNamespace(block_reason="SAFETY"),
        )
        client = _mock_client_returning(blocked_resp)

        with use_provider(GeminiProvider()), patch.object(
            gemini_mod, "get_gemini_client", return_value=client
        ):
            with self.assertLogs("utils.llm", level="WARNING") as captured:
                with self.assertRaises(AIBlockedResponseError) as ctx:
                    gemini_mod.generate_json_response(
                        system_instruction="sys",
                        prompt=f"Evaluate resume:\n{sentinel_resume}",
                        max_attempts=1,
                    )

        self.assertFalse(blocked_resp.text_accessed, "Must inspect prompt_feedback/candidates before reading .text")
        self.assertIsInstance(ctx.exception, AIResponseFormatError)

        user_msg = format_ai_error_for_user(ctx.exception)
        self.assertIn("could not be completed", user_msg.lower())
        self.assertIn("blocked", user_msg.lower())
        self.assertIn("edit", user_msg.lower())
        self.assertIn("try again", user_msg.lower())

        log_output = "\n".join(captured.output)
        self.assertIn("blocked", log_output.lower())
        self.assertNotIn(sentinel_resume, log_output)

    def test_candidate_finish_reason_safety_detected_before_reading_text(self):
        safety_candidate = _make_candidate(text=None, finish_reason="SAFETY", parts=[])
        blocked_resp = _ExplodingTextResponse(
            candidates=[safety_candidate],
            prompt_feedback=types.SimpleNamespace(block_reason="BLOCK_REASON_UNSPECIFIED"),
        )
        client = _mock_client_returning(blocked_resp)

        with use_provider(GeminiProvider()), patch.object(
            gemini_mod, "get_gemini_client", return_value=client
        ):
            with self.assertLogs("utils.llm", level="WARNING") as captured:
                with self.assertRaises(AIBlockedResponseError) as ctx:
                    gemini_mod.generate_text_response(
                        system_instruction="sys",
                        prompt="CONFIDENTIAL_RESUME_LINE",
                        max_attempts=1,
                    )

        self.assertFalse(blocked_resp.text_accessed)
        self.assertIn("SAFETY", ctx.exception.block_reason)
        log_output = "\n".join(captured.output)
        self.assertIn("blocked", log_output.lower())
        self.assertNotIn("CONFIDENTIAL_RESUME_LINE", log_output)

    def test_empty_candidates_and_empty_parts_detected_before_reading_text(self):
        sentinel_resume = "PRIVATE_RESUME_SECRET_ABC"
        for empty_resp in (
            _ExplodingTextResponse(candidates=[]),
            _ExplodingTextResponse(candidates=None),
            _ExplodingTextResponse(candidates=[_make_candidate(text=None, finish_reason="STOP", parts=[])]),
        ):
            client = _mock_client_returning(empty_resp)
            with use_provider(GeminiProvider()), patch.object(
                gemini_mod, "get_gemini_client", return_value=client
            ):
                with self.assertLogs("utils.llm", level="WARNING") as captured:
                    with self.assertRaises(AIEmptyResponseError) as ctx:
                        gemini_mod.generate_json_response(
                            system_instruction="sys",
                            prompt=sentinel_resume,
                            max_attempts=1,
                        )

            self.assertFalse(empty_resp.text_accessed)
            user_msg = format_ai_error_for_user(ctx.exception)
            self.assertIn("could not be completed", user_msg.lower())
            self.assertIn("empty response", user_msg.lower())
            self.assertIn("retry", user_msg.lower())
            self.assertIn("edit", user_msg.lower())

            log_output = "\n".join(captured.output)
            self.assertIn("empty", log_output.lower())
            self.assertNotIn(sentinel_resume, log_output)

    def test_normal_response_succeeds_from_candidate_parts_and_text_mock(self):
        cand_resp = types.SimpleNamespace(
            candidates=[_make_candidate(text='{"ats_score": 87, "summary": "Strong profile"}')],
            prompt_feedback=types.SimpleNamespace(block_reason="BLOCK_REASON_UNSPECIFIED"),
            usage_metadata=None,
        )
        client = _mock_client_returning(cand_resp)
        with use_provider(GeminiProvider()), patch.object(
            gemini_mod, "get_gemini_client", return_value=client
        ):
            parsed = gemini_mod.generate_json_response(
                system_instruction="sys",
                prompt="Evaluate resume",
                max_attempts=1,
            )
        self.assertEqual(parsed, {"ats_score": 87, "summary": "Strong profile"})

        # Legacy mock returning only .text (no candidates attribute) still works cleanly
        simple_mock = types.SimpleNamespace(text='{"status": "ok"}', usage_metadata=None)
        self.assertEqual(extract_gemini_response_text(simple_mock), '{"status": "ok"}')

    def test_streaming_and_direct_helper_handle_blocked_response_gracefully(self):
        blocked_chunk = _ExplodingTextResponse(
            candidates=[_make_candidate(finish_reason="PROHIBITED_CONTENT", parts=[])]
        )
        client = _mock_client_returning(blocked_chunk)

        with use_provider(GeminiProvider()), patch.object(
            gemini_mod, "get_gemini_client", return_value=client
        ):
            events = list(
                gemini_mod.stream_json_response_sections(
                    system_instruction="sys",
                    prompt="Resume containing SENSITIVE_USER_RESUME",
                )
            )

        self.assertFalse(blocked_chunk.text_accessed)
        stream_errors = [payload for kind, payload in events if kind == "_stream_error"]
        self.assertEqual(len(stream_errors), 1)
        self.assertIn("could not be completed", stream_errors[0]["error"].lower())
        self.assertIn("blocked", stream_errors[0]["error"].lower())

        import google.genai as genai

        with patch.object(genai, "Client", lambda *a, **kw: _mock_client_returning(blocked_chunk)):
            with self.assertRaises(AIBlockedResponseError):
                _polish_with_ai("polish text", api_key="test-key-1234567890")
        self.assertFalse(blocked_chunk.text_accessed)


if __name__ == "__main__":
    unittest.main()
