"""Tests verifying configurable wall-clock timeouts across Gemini call paths (#1988)."""

import os
import sys
import tempfile
import threading
import time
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
from utils import llm_provider as legacy_llm_provider  # noqa: E402
from utils.cold_outreach_service import _polish_with_ai  # noqa: E402
from utils.llm.base import LLMProvider, LLMRequest, LLMResponse  # noqa: E402
from utils.llm.errors import AITimeoutError, format_ai_error_for_user  # noqa: E402
from utils.llm.gemini_provider import (  # noqa: E402
    DEFAULT_GEMINI_REQUEST_TIMEOUT,
    get_gemini_request_timeout,
)
from utils.llm.service import use_provider  # noqa: E402
from utils.prompt_eval_runner import LiveGeminiProvider  # noqa: E402


class _SlowGeminiProvider(LLMProvider):
    provider_name = "gemini"

    def __init__(self, release_event: threading.Event, delay_sec: float = 2.0):
        self.release_event = release_event
        self.delay_sec = delay_sec
        self.calls = 0

    @property
    def default_model(self) -> str:
        return "gemini-2.5-flash"

    def is_configured(self) -> bool:
        return True

    def generate_text(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        self.release_event.wait(timeout=self.delay_sec)
        return LLMResponse(text="too late", model=self.default_model, provider=self.provider_name)

    def generate_json(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        self.release_event.wait(timeout=self.delay_sec)
        return LLMResponse(text='{"status": "too_late"}', model=self.default_model, provider=self.provider_name)

    def stream_text(self, request: LLMRequest):
        self.calls += 1
        self.release_event.wait(timeout=self.delay_sec)
        yield '{"resume_analysis": {"ats_score": 80}}'

    def health_check(self, timeout=None):
        return {"status": "operational"}


class TestGeminiTimeout1988(unittest.TestCase):
    def setUp(self):
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._db_patch = patch.object(config, "DATABASE_PATH", Path(self._tmp_dir.name) / "timeout_test.db")
        self._db_patch.start()

    def tearDown(self):
        self._db_patch.stop()
        self._tmp_dir.cleanup()

    def test_default_and_configurable_timeout_resolution(self):
        self.assertEqual(DEFAULT_GEMINI_REQUEST_TIMEOUT, 30.0)
        self.assertEqual(config.Config.GEMINI_REQUEST_TIMEOUT, config.GEMINI_REQUEST_TIMEOUT)

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GEMINI_REQUEST_TIMEOUT", None)
            with patch.object(config, "GEMINI_REQUEST_TIMEOUT", 18.0):
                self.assertEqual(get_gemini_request_timeout(), 18.0)
            with patch.object(config, "GEMINI_REQUEST_TIMEOUT", -5.0), patch.object(
                config, "AI_REQUEST_TIMEOUT", 0.0
            ):
                self.assertEqual(get_gemini_request_timeout(), 30.0)

        with patch.dict(os.environ, {"GEMINI_REQUEST_TIMEOUT": "12.5"}):
            self.assertEqual(get_gemini_request_timeout(), 12.5)
            self.assertEqual(get_gemini_request_timeout(4.0), 4.0)

    def test_slow_generate_json_times_out_logs_and_returns_friendly_retry_message(self):
        release = threading.Event()
        slow_provider = _SlowGeminiProvider(release_event=release, delay_sec=2.0)

        try:
            start = time.monotonic()
            with use_provider(slow_provider):
                with self.assertLogs("utils.llm", level="WARNING") as captured_logs:
                    with self.assertRaises(AITimeoutError) as ctx:
                        gemini_mod.generate_json_response(
                            system_instruction="sys",
                            prompt="analyze resume",
                            request_timeout=0.05,
                            max_attempts=2,
                            initial_delay=0.0,
                            jitter=False,
                            _sleep_fn=lambda _: None,
                        )
            elapsed = time.monotonic() - start
        finally:
            release.set()

        self.assertLess(elapsed, 0.5, f"Hung Gemini call blocked worker for {elapsed:.2f}s")
        self.assertEqual(slow_provider.calls, 2)

        log_text = "\n".join(captured_logs.output).lower()
        self.assertIn("timed out", log_text)

        friendly = format_ai_error_for_user(ctx.exception)
        self.assertIn("timed out", ctx.exception.user_friendly_message.lower())
        self.assertIn("try again", friendly.lower())

    def test_slow_generate_text_times_out_without_blocking_worker(self):
        release = threading.Event()
        slow_provider = _SlowGeminiProvider(release_event=release, delay_sec=2.0)

        try:
            with patch.dict(os.environ, {"GEMINI_REQUEST_TIMEOUT": "0.05"}):
                start = time.monotonic()
                with use_provider(slow_provider):
                    with self.assertRaises(AITimeoutError):
                        gemini_mod.generate_text_response(
                            system_instruction="sys",
                            prompt="say hi",
                            max_attempts=1,
                        )
                elapsed = time.monotonic() - start
        finally:
            release.set()

        self.assertLess(elapsed, 0.5)
        self.assertEqual(slow_provider.calls, 1)

    def test_slow_streaming_gemini_call_aborts_and_emits_friendly_error(self):
        release = threading.Event()
        slow_provider = _SlowGeminiProvider(release_event=release, delay_sec=2.0)

        try:
            start = time.monotonic()
            with use_provider(slow_provider):
                events = list(
                    gemini_mod._llm_stream_json_sections(
                        system_instruction="sys",
                        prompt="stream sections",
                        request_timeout=0.05,
                    )
                )
            elapsed = time.monotonic() - start
        finally:
            release.set()

        self.assertLess(elapsed, 0.5)
        error_events = [payload for kind, payload in events if kind == "_stream_error"]
        self.assertEqual(len(error_events), 1)
        self.assertIn("timed out", error_events[0]["error"].lower())
        self.assertIn("try again", error_events[0]["error"].lower())

    def test_direct_gemini_helpers_enforce_configured_timeout(self):
        release = threading.Event()

        class _SlowModels:
            def generate_content(self, **kwargs):
                release.wait(timeout=2.0)
                return types.SimpleNamespace(text="delayed")

        class _SlowClient:
            def __init__(self, *a, **kw):
                self.models = _SlowModels()

        import google.genai as genai

        try:
            with patch.object(genai, "Client", _SlowClient), patch.dict(
                os.environ, {"GEMINI_REQUEST_TIMEOUT": "0.05"}
            ):
                # 1. Cold outreach polish helper
                t0 = time.monotonic()
                with self.assertRaises(AITimeoutError):
                    _polish_with_ai("polish note", api_key="test-key-1234567890")
                self.assertLess(time.monotonic() - t0, 0.5)

                # 2. Legacy LLMProvider Gemini wrapper
                t1 = time.monotonic()
                with self.assertRaises(legacy_llm_provider.LLMProviderError) as legacy_exc:
                    legacy_llm_provider.GeminiHostedProvider(api_key="test-key-1234567890").generate_raw(
                        "sys", "hello"
                    )
                self.assertLess(time.monotonic() - t1, 0.5)
                self.assertIn("timed out", str(legacy_exc.exception).lower())

                # 3. Live prompt eval runner
                t2 = time.monotonic()
                with self.assertRaises(AITimeoutError):
                    LiveGeminiProvider(api_key="test-key-1234567890").generate("sys", "eval prompt")
                self.assertLess(time.monotonic() - t2, 0.5)
        finally:
            release.set()

    def test_timeout_documented_in_readme_and_env_example(self):
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        env_example = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")

        self.assertIn("GEMINI_REQUEST_TIMEOUT=30.0", readme)
        self.assertIn("GEMINI_REQUEST_TIMEOUT=30.0", env_example)
        self.assertIn("timed out", readme.lower())


if __name__ == "__main__":
    unittest.main()
