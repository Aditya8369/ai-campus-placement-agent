# Pluggable LLM Provider Architecture Guide

The AI Campus Placement Agent decouples application agents and routes from any single AI vendor SDK through the `utils.llm` abstraction layer. This makes it straightforward to use Google Gemini in production, switch to an OpenAI-compatible HTTP endpoint or local model (such as Ollama, vLLM, or LM Studio) for development, or run the entire suite offline using the deterministic fake provider.

---

## 1. Architecture Overview

```text
agents/* & routes/*
        │
        ▼
utils/gemini.py (backward-compatible facade)
        │
        ▼
utils/llm/service.py  (Shared layer: retries, backoff, timeouts, PII redaction,
        │              JSON extraction/repair, token telemetry, error mapping)
        ▼
utils/llm/base.py     (LLMProvider interface: generate_text, generate_json, stream_text)
   ├── GeminiProvider            (utils/llm/gemini_provider.py)  — default
   ├── OpenAICompatibleProvider  (utils/llm/openai_provider.py)  — OpenAI / Ollama / vLLM
   └── FakeLLMProvider           (utils/llm/fake_provider.py)    — offline / test mode
```

All cross-cutting logic lives in **one shared layer** (`utils/llm/service.py` and `utils/llm/errors.py`):
- **Retries & Exponential Backoff**: Transient errors (`429`, `500`, `502`, `503`, timeouts, connection errors) retry automatically with jitter; permanent errors (`400`, `401`, `403`, JSON format failures) fail fast.
- **Timeouts**: `GEMINI_REQUEST_TIMEOUT` / `AI_REQUEST_TIMEOUT` is passed uniformly via `LLMRequest.timeout`.
- **Canonical Error Mapping**: Every provider exception (`google.genai.errors.APIError`, `urllib.error.HTTPError`, `URLError`, `TimeoutError`, etc.) is translated via `classify_provider_error()` into the same `AIAnalysisError` hierarchy (`AIRateLimitError`, `AITimeoutError`, `AINetworkError`, `AIAuthError`, `AIServiceUnavailableError`, `AIBadRequestError`, `AIResponseFormatError`).
- **Token Accounting & Privacy**: PII redaction runs on prompts before calling any provider, and normalized `TokenUsage` counts feed `ai_call_metrics` and `gemini_api_logs`.

---

## 2. Selecting & Configuring a Provider

Set `LLM_PROVIDER` (or `AI_PROVIDER`) in your `.env` file or environment variables:

| Provider | Accepted `LLM_PROVIDER` Values | Required / Optional Env Variables | Notes |
|---|---|---|---|
| **Google Gemini** (default) | `gemini`, `google`, `google_gemini` | `GEMINI_API_KEY`, `GEMINI_MODEL` (default `gemini-2.5-flash`) | Default production backend. |
| **OpenAI-Compatible HTTP** | `openai_compatible`, `openai`, `ollama`, `local` | `OPENAI_API_KEY` (or `LLM_API_KEY`), `OPENAI_BASE_URL` (or `LLM_BASE_URL`), `OPENAI_MODEL` (or `LLM_MODEL`) | Works with OpenAI, Ollama (`http://localhost:11434/v1`), vLLM, LM Studio, Groq, etc. |
| **Fake (Offline / Tests)** | `fake`, `mock`, `test`, `offline` | Optional `LLM_MODEL`, `FAKE_LLM_RESPONSE` | Zero network calls; ideal for unit tests & offline dev. |

### Example: Local Development with Ollama

```bash
LLM_PROVIDER=openai_compatible
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_MODEL=llama3.1
# API key is optional for localhost endpoints
```

### Example: Offline Tests & CI (`fake` provider)

```bash
LLM_PROVIDER=fake
pytest tests/ -v
```

---

## 3. How to Add a New Provider

Adding another LLM backend (for example, Anthropic, AWS Bedrock, or a custom internal gateway) requires implementing a single subclass of `LLMProvider` and registering it — **no agent or route code changes are needed**.

### Step 1: Subclass `LLMProvider`

Create a new module under `utils/llm/` (for example, `utils/llm/anthropic_provider.py`) and implement `default_model`, `generate_text`, and `generate_json`:

```python
from __future__ import annotations

import os
from typing import Optional
from utils.llm.base import LLMProvider, LLMRequest, LLMResponse, TokenUsage
from utils.llm.errors import AIAuthError


class MyCustomProvider(LLMProvider):
    provider_name = "my_custom"

    @property
    def default_model(self) -> str:
        return os.getenv("MY_CUSTOM_MODEL", "custom-model-v1")

    def is_configured(self) -> bool:
        return bool(os.getenv("MY_CUSTOM_API_KEY", "").strip())

    def generate_text(self, request: LLMRequest) -> LLMResponse:
        if not self.is_configured():
            raise AIAuthError("Missing MY_CUSTOM_API_KEY")

        model = request.model or self.default_model
        # Send HTTP/SDK call respecting `request.timeout` and `request.temperature`
        raw_text, prompt_tok, completion_tok = self._call_backend(
            prompt=request.prompt,
            system_instruction=request.system_instruction,
            model=model,
            timeout=request.timeout,
            json_mode=False,
        )
        return LLMResponse(
            text=raw_text,
            usage=TokenUsage(
                prompt_tokens=prompt_tok,
                completion_tokens=completion_tok,
                total_tokens=prompt_tok + completion_tok,
            ),
            model=model,
            provider=self.provider_name,
        )

    def generate_json(self, request: LLMRequest) -> LLMResponse:
        # Use `request.schema_hint` natively or include schema instructions in the prompt
        ...
```

### Step 2: Register the Provider

Register the factory in `utils/llm/service.py` (inside `_register_builtin_providers()`) or at application startup using `register_provider`:

```python
from utils.llm import register_provider
from utils.llm.anthropic_provider import MyCustomProvider

register_provider("my_custom", MyCustomProvider, aliases=["custom"])
```

Once registered, setting `LLM_PROVIDER=my_custom` routes all agents, summaries, bullet rewrites, cover letters, interviews, and section retries through the new backend while preserving shared retries, PII redaction, token tracking, and error mapping.

### Step 3: Verify Error Mapping & Secret Scrubbing

1. If your transport raises `urllib.error.HTTPError`, `TimeoutError`, `ConnectionError`, or an exception with `.code` / `.status_code`, `classify_provider_error()` maps `429`, `500/502/503`, `401/403`, `400`, and timeouts automatically into `AIAnalysisError` subclasses.
2. For custom SDK exceptions without `.code` or `.status_code`, either catch and raise an appropriate `AIAnalysisError` subclass (`AIRateLimitError`, `AIAuthError`, `AITimeoutError`, etc.) inside your provider or attach an HTTP status attribute so shared retry logic knows whether to retry.
3. Add a unit test under `tests/` verifying `generate_text`, `generate_json` (including `schema_hint`), token usage normalization, and error mapping.
