"""
Tests for the pluggable LLM Provider Interface, Shared Retry/Error Layer,
OpenAI-Compatible HTTP Provider, and Offline Fake Provider (#983).
"""

import io
import json
import socket
import urllib.error

import pytest

import config
from utils.gemini import (
    AIAuthError,
    AIBadRequestError,
    AINetworkError,
    AIRateLimitError,
    AIResponseFormatError,
    AIServiceUnavailableError,
    AITimeoutError,
    generate_json_response,
    generate_text_response,
    scrub_api_key,
    stream_json_response_sections,
)
from utils.llm import (
    FakeLLMProvider,
    GeminiProvider,
    LLMProvider,
    LLMRequest,
    LLMResponse,
    OpenAICompatibleProvider,
    TokenUsage,
    classify_provider_error,
    get_provider,
    is_ai_configured,
    register_provider,
    use_provider,
)


def test_default_provider_is_gemini_and_uses_legacy_client_factory(monkeypatch):
    """Default configuration selects GeminiProvider and preserves get_gemini_client mocking."""
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")

    provider = get_provider()
    assert isinstance(provider, GeminiProvider)

    class _Usage:
        prompt_token_count = 42
        candidates_token_count = 18
        total_token_count = 60

    class _Resp:
        text = '{"ok": true, "score": 91}'
        usage_metadata = _Usage()

    captured = {}

    class _Models:
        def generate_content(self, model=None, contents=None, config=None):
            captured["model"] = model
            captured["contents"] = contents
            captured["config"] = config
            return _Resp()

    class _Client:
        models = _Models()

    monkeypatch.setattr("utils.gemini.get_gemini_client", lambda timeout=None: _Client())

    result = generate_json_response("System prompt", "Candidate prompt", max_retries=0)
    assert result == {"ok": True, "score": 91}
    assert captured["contents"] == "Candidate prompt"


def test_fake_provider_selected_by_env_runs_without_network(monkeypatch):
    """Setting LLM_PROVIDER=fake runs analysis/text/streaming with zero network calls."""
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    provider = get_provider()
    assert isinstance(provider, FakeLLMProvider)
    assert is_ai_configured() is True

    text_resp = generate_text_response("Be concise.", "Summarize Python skills.", max_retries=0)
    assert isinstance(text_resp, LLMResponse)
    assert text_resp.provider == "fake"
    assert text_resp.usage.total_tokens > 0
    assert text_resp.text.strip() != ""

    json_resp = generate_json_response("Return JSON", "Analyze resume_analysis and job_match.", max_retries=0)
    assert isinstance(json_resp, dict)
    assert "resume_analysis" in json_resp
    assert "job_match" in json_resp

    events = list(stream_json_response_sections("Return JSON", "Stream analysis sections"))
    sec_names = [name for name, _ in events]
    assert "resume_analysis" in sec_names
    assert "_stream_error" not in sec_names


def test_fake_provider_retries_transient_error_via_shared_layer():
    """Shared execution layer retries transient provider errors and records calls + schema hints."""
    fake = FakeLLMProvider(
        responses=[
            AIRateLimitError("429 busy"),
            {"skills": ["Python", "SQL"]},
        ]
    )
    sleep_delays = []
    schema_hint = {"type": "object", "properties": {"skills": {"type": "array"}}}

    with use_provider(fake):
        out = generate_json_response(
            "Extract skills",
            "Contact: student@example.edu Python SQL",
            schema_hint=schema_hint,
            max_retries=2,
            initial_delay=0.5,
            backoff_factor=2.0,
            jitter=False,
            _sleep_fn=lambda d: sleep_delays.append(d),
        )

    assert out == {"skills": ["Python", "SQL"]}
    assert len(sleep_delays) == 1
    assert sleep_delays[0] == pytest.approx(0.5)
    assert len(fake.calls) == 2
    assert fake.calls[0]["schema_hint"] == schema_hint
    # Shared PII redaction runs before hitting the provider
    assert "student@example.edu" not in fake.calls[0]["prompt"]
    assert "[EMAIL]" in fake.calls[0]["prompt"]


def test_openai_compatible_provider_selection_schema_hints_and_usage(monkeypatch):
    """OpenAI-compatible provider honors env config, sends schema hints, and maps token usage."""
    monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-1234567890abcdefghijklmnop")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.example-llm.test/v1")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini-test")

    selected = get_provider()
    assert isinstance(selected, OpenAICompatibleProvider)
    assert selected.default_model == "gpt-4o-mini-test"
    assert selected.is_configured() is True

    captured_requests = []

    def fake_urlopen(req, timeout):
        body = json.loads(req.data.decode("utf-8"))
        captured_requests.append(
            {
                "url": req.full_url,
                "headers": dict(req.header_items()),
                "body": body,
                "timeout": timeout,
            }
        )
        return json.dumps(
            {
                "id": "chatcmpl-123",
                "model": "gpt-4o-mini-test",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": '{"ats_score": 88, "summary": "Strong match"}',
                        }
                    }
                ],
                "usage": {
                    "prompt_tokens": 111,
                    "completion_tokens": 22,
                    "total_tokens": 133,
                },
            }
        )

    schema = {
        "type": "object",
        "properties": {
            "ats_score": {"type": "integer"},
            "summary": {"type": "string"},
        },
        "required": ["ats_score", "summary"],
    }

    provider = OpenAICompatibleProvider(http_opener=fake_urlopen)
    with use_provider(provider):
        parsed = generate_json_response(
            "You are a resume reviewer.",
            "Evaluate this candidate.",
            schema_hint=schema,
            request_timeout=12.5,
            max_retries=0,
        )
        text_res = generate_text_response(
            "You are concise.",
            "Say ready.",
            request_timeout=8.0,
            max_retries=0,
        )

    assert parsed == {"ats_score": 88, "summary": "Strong match"}
    assert len(captured_requests) == 2

    json_req = captured_requests[0]
    assert json_req["url"] == "https://api.example-llm.test/v1/chat/completions"
    assert json_req["timeout"] == 12.5
    assert json_req["body"]["model"] == "gpt-4o-mini-test"
    assert json_req["body"]["response_format"]["type"] == "json_schema"
    assert json_req["body"]["response_format"]["json_schema"]["schema"] == schema

    assert text_res.usage.prompt_tokens == 111
    assert text_res.usage.completion_tokens == 22
    assert text_res.usage.total_tokens == 133


def test_openai_local_endpoint_works_without_api_key_and_remote_requires_key(monkeypatch):
    """Localhost OpenAI-compatible URLs (e.g. Ollama) work without a key; remote requires one."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(config, "OPENAI_API_KEY", "")
    monkeypatch.setattr(config, "LLM_API_KEY", "")

    local_provider = OpenAICompatibleProvider(base_url="http://localhost:11434/v1", model="llama3.1")
    assert local_provider.is_configured() is True

    remote_provider = OpenAICompatibleProvider(base_url="https://api.openai.com/v1")
    assert remote_provider.is_configured() is False
    with use_provider(remote_provider):
        with pytest.raises(AIAuthError):
            generate_text_response("sys", "hi", max_retries=2)


def test_http_provider_errors_map_to_canonical_application_errors():
    """HTTP / URLError / timeout failures from non-Gemini providers map to AIAnalysisError subclasses."""
    def _http_err(code: int, body: str):
        return urllib.error.HTTPError(
            url="https://api.openai.com/v1/chat/completions",
            code=code,
            msg=f"HTTP {code}",
            hdrs=None,
            fp=io.BytesIO(body.encode("utf-8")),
        )

    err_429 = classify_provider_error(_http_err(429, '{"error":"rate limit"}'), provider_name="OpenAI")
    assert isinstance(err_429, AIRateLimitError)
    assert err_429.retryable is True

    err_503 = classify_provider_error(_http_err(503, "Service Unavailable"), provider_name="OpenAI")
    assert isinstance(err_503, AIServiceUnavailableError)
    assert err_503.retryable is True

    err_401 = classify_provider_error(_http_err(401, "Invalid API key sk-secretkey1234567890abcdef"), provider_name="OpenAI")
    assert isinstance(err_401, AIAuthError)
    assert err_401.retryable is False
    assert "sk-secretkey1234567890abcdef" not in str(err_401)

    err_400 = classify_provider_error(_http_err(400, "Bad request"), provider_name="OpenAI")
    assert isinstance(err_400, AIBadRequestError)
    assert err_400.retryable is False

    err_timeout = classify_provider_error(socket.timeout("timed out"), provider_name="OpenAI")
    assert isinstance(err_timeout, AITimeoutError)
    assert err_timeout.retryable is True

    err_net = classify_provider_error(urllib.error.URLError("Connection refused"), provider_name="OpenAI")
    assert isinstance(err_net, AINetworkError)
    assert err_net.retryable is True


def test_http_retry_and_fail_fast_shared_layer():
    """HTTP 429 retries through shared backoff loop while HTTP 401 fails fast on attempt 1."""
    attempts = {"count": 0}

    def retry_then_ok(req, timeout):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise urllib.error.HTTPError(
                req.full_url, 429, "Too Many Requests", None, io.BytesIO(b"rate limit")
            )
        return json.dumps({"choices": [{"message": {"content": '{"recovered": true}'}}]})

    provider = OpenAICompatibleProvider(api_key="sk-validtest1234567890abcdef", http_opener=retry_then_ok)
    sleeps = []
    with use_provider(provider):
        res = generate_json_response("sys", "prompt", max_retries=2, jitter=False, _sleep_fn=lambda d: sleeps.append(d))
    assert res == {"recovered": True}
    assert attempts["count"] == 2
    assert len(sleeps) == 1

    fail_attempts = {"count": 0}

    def permanent_401(req, timeout):
        fail_attempts["count"] += 1
        raise urllib.error.HTTPError(
            req.full_url, 401, "Unauthorized", None, io.BytesIO(b"invalid key")
        )

    provider_401 = OpenAICompatibleProvider(api_key="sk-invalid1234567890abcdef", http_opener=permanent_401)
    with use_provider(provider_401):
        with pytest.raises(AIAuthError):
            generate_json_response("sys", "prompt", max_retries=3, _sleep_fn=lambda _: None)
    assert fail_attempts["count"] == 1

    provider_bad_json = OpenAICompatibleProvider(
        api_key="sk-validtest1234567890abcdef",
        http_opener=lambda req, timeout: json.dumps(
            {"choices": [{"message": {"content": "not valid json {{"}}]}
        ),
    )
    with use_provider(provider_bad_json):
        with pytest.raises(AIResponseFormatError):
            generate_json_response("sys", "prompt", max_retries=0)


def test_custom_provider_registration_and_unknown_provider_error(monkeypatch):
    """New custom providers can be registered cleanly; unknown providers raise AIBadRequestError."""
    class CustomEchoProvider(LLMProvider):
        provider_name = "custom_echo"

        @property
        def default_model(self) -> str:
            return "echo-v1"

        def generate_text(self, request: LLMRequest) -> LLMResponse:
            return LLMResponse(
                text=f"ECHO:{request.prompt}",
                usage=TokenUsage(prompt_tokens=3, completion_tokens=5, total_tokens=8),
                model=self.default_model,
                provider=self.provider_name,
            )

        def generate_json(self, request: LLMRequest) -> LLMResponse:
            return LLMResponse(
                text=json.dumps({"echo": request.prompt}),
                usage=TokenUsage(prompt_tokens=3, completion_tokens=6, total_tokens=9),
                model=self.default_model,
                provider=self.provider_name,
            )

    register_provider("custom_echo", CustomEchoProvider)
    monkeypatch.setenv("LLM_PROVIDER", "custom_echo")

    resp = generate_json_response("sys", "hello custom", max_retries=0)
    assert resp == {"echo": "hello custom"}

    monkeypatch.setenv("LLM_PROVIDER", "nonexistent_vendor")
    with pytest.raises(AIBadRequestError):
        get_provider()


def test_status_service_and_secret_scrubbing(monkeypatch):
    """check_ai_service reflects non-Gemini providers and scrub_api_key redacts OpenAI & Gemini keys."""
    from utils.status_service import check_ai_service

    monkeypatch.setenv("LLM_PROVIDER", "fake")
    status = check_ai_service()
    assert status["status"] == "operational"
    assert status["details"]["provider"] == "Fake LLM Provider"
    assert status["details"]["configured"] is True

    secret = "sk-proj-abc1234567890xyz987654321"
    scrubbed = scrub_api_key(f"Authorization: Bearer {secret}")
    assert secret not in scrubbed
    assert "[REDACTED_SECRET]" in scrubbed
