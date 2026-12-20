"""
LLM Provider Interface & Local Model Support
============================================
Abstracts AI model execution behind a unified provider interface so colleges
and students can choose between:
- Hosted API (`gemini`): Google Gemini API
- Local Model Server (`ollama` / `local`): Ollama running locally on the machine

Selected via `LLM_PROVIDER` environment variable (no code changes required).
Includes structural output validation with a single automatic retry when a
smaller local model returns malformed JSON, and friendly user-facing errors.
"""

import json
import logging
import os
import re
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

logger = logging.getLogger(__name__)

CODE_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


class LLMProviderError(Exception):
    """Base error raised by LLM providers with user-friendly messages."""


class MalformedModelOutputError(LLMProviderError):
    """Raised when model output remains malformed after retry."""


class LocalProviderConnectionError(LLMProviderError):
    """Raised when a local model server (e.g. Ollama) is unreachable."""


class BaseLLMProvider(ABC):
    """Interface for hosted and local LLM providers."""

    provider_id: str = "base"
    display_name: str = "Base Provider"
    is_local: bool = False
    model_name: str = ""

    @abstractmethod
    def generate_raw(
        self,
        system_instruction: str,
        prompt: str,
        request_timeout: Optional[float] = None,
    ) -> str:
        """Executes a prompt and returns the raw text output from the model."""

    def get_info(self) -> Dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "model_name": self.model_name,
            "is_local": self.is_local,
            "data_destination": (
                "Local machine only (no external API calls)"
                if self.is_local
                else "Hosted external API (Google Gemini)"
            ),
        }


class GeminiHostedProvider(BaseLLMProvider):
    """Hosted Google Gemini API provider."""

    provider_id = "gemini"
    display_name = "Google Gemini (Hosted API)"
    is_local = False

    def __init__(self, model_name: Optional[str] = None, api_key: Optional[str] = None):
        self.model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")

    def generate_raw(
        self,
        system_instruction: str,
        prompt: str,
        request_timeout: Optional[float] = None,
    ) -> str:
        if not isinstance(prompt, str) or not prompt.strip():
            raise LLMProviderError("Cannot send an empty prompt to Gemini.")

        from google import genai
        from google.genai import types
        from utils.llm.gemini_provider import (
            build_configured_gemini_client,
            get_gemini_request_timeout,
            run_with_timeout,
        )

        if not self.api_key:
            raise LLMProviderError(
                "Gemini API key is not configured. Set GEMINI_API_KEY or switch LLM_PROVIDER=ollama."
            )

        timeout_sec = get_gemini_request_timeout(request_timeout)
        client = build_configured_gemini_client(self.api_key, timeout=timeout_sec)
        cfg_kwargs: Dict[str, Any] = {
            "system_instruction": system_instruction,
            "response_mime_type": "application/json",
            "temperature": float(getattr(config, "GEMINI_TEMPERATURE", 0.0)),
            "top_p": float(getattr(config, "GEMINI_TOP_P", 0.1)),
        }
        try:
            cfg_kwargs["http_options"] = types.HttpOptions(timeout=int(timeout_sec * 1000))
        except Exception:
            pass
        try:
            response = run_with_timeout(
                lambda: client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(**cfg_kwargs),
                ),
                timeout_seconds=timeout_sec,
                operation_name=f"GeminiProvider ({self.model_name})",
            )
        except Exception as exc:
            if "timed out" in str(exc).lower() or "timeout" in str(exc).lower():
                raise LLMProviderError(
                    f"The AI request timed out after {timeout_sec:g}s. Please try again in a moment."
                ) from exc
            raise
        return getattr(response, "text", "") or ""


class OllamaLocalProvider(BaseLLMProvider):
    """Local Ollama model server provider (keeps resume data on the machine)."""

    provider_id = "ollama"
    display_name = "Ollama (Local Model Server)"
    is_local = True

    def __init__(
        self,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        raw_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.base_url = raw_url.rstrip("/")
        self.model_name = model_name or os.getenv("OLLAMA_MODEL", "llama3.1")
        self.timeout = timeout if timeout is not None else float(os.getenv("OLLAMA_TIMEOUT", "60"))

    def generate_raw(
        self,
        system_instruction: str,
        prompt: str,
        request_timeout: Optional[float] = None,
    ) -> str:
        import config

        endpoint = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model_name,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": prompt},
            ],
            "options": {
                "temperature": float(getattr(config, "AI_TEMPERATURE", 0.0)),
                "top_p": float(getattr(config, "AI_TOP_P", 0.1)),
            },
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        effective_timeout = request_timeout or self.timeout
        try:
            with urllib.request.urlopen(req, timeout=effective_timeout) as resp:
                raw_resp = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise LocalProviderConnectionError(
                f"Local Ollama server returned HTTP {exc.code}. Check that model '{self.model_name}' is pulled."
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LocalProviderConnectionError(
                f"Could not connect to local Ollama server at {self.base_url}. "
                f"Please start Ollama (`ollama serve`) and ensure '{self.model_name}' is available."
            ) from exc

        try:
            data = json.loads(raw_resp)
        except json.JSONDecodeError as exc:
            raise MalformedModelOutputError(
                "Local Ollama server returned an unreadable response. Please retry."
            ) from exc

        message = data.get("message") or {}
        content = message.get("content") or data.get("response") or ""
        return str(content)


class FakeLLMProvider(BaseLLMProvider):
    """Deterministic fake provider for offline tests (no API key or local server needed)."""

    provider_id = "fake"
    display_name = "Fake Test Provider"
    is_local = True

    def __init__(
        self,
        responses: Optional[Sequence[str]] = None,
        responder: Optional[Callable[[str, str, int], str]] = None,
        model_name: str = "fake-model-v1",
    ):
        self._responses = list(responses or [])
        self._responder = responder
        self.model_name = model_name
        self.calls: List[Dict[str, str]] = []

    def generate_raw(
        self,
        system_instruction: str,
        prompt: str,
        request_timeout: Optional[float] = None,
    ) -> str:
        attempt_idx = len(self.calls)
        self.calls.append({"system_instruction": system_instruction, "prompt": prompt})
        if self._responder is not None:
            return self._responder(system_instruction, prompt, attempt_idx)
        if attempt_idx < len(self._responses):
            return self._responses[attempt_idx]
        if self._responses:
            return self._responses[-1]
        return "{}"


def get_active_provider_name() -> str:
    """Reads configured provider from AI_STUB_ENABLED / LLM_PROVIDER env vars or config."""
    for env_key in ("AI_STUB_ENABLED", "USE_AI_STUB"):
        raw_flag = os.getenv(env_key)
        if raw_flag is not None and raw_flag.strip().lower() in ("1", "true", "yes", "on"):
            return "fake"

    raw = os.getenv("LLM_PROVIDER") or os.getenv("AI_PROVIDER")
    if not raw:
        try:
            import config
            if getattr(config, "AI_STUB_ENABLED", False):
                return "fake"
            raw = getattr(config, "LLM_PROVIDER", "gemini")
        except Exception:
            raw = "gemini"
    normalized = str(raw).strip().lower()
    if normalized in ("fake", "stub", "mock", "test", "offline", "deterministic"):
        return "fake"
    if normalized in ("ollama", "local"):
        return "ollama"
    return "gemini"


def get_active_provider() -> BaseLLMProvider:
    """Instantiates the active provider based on environment configuration."""
    name = get_active_provider_name()
    if name == "fake":
        return FakeLLMProvider()
    if name == "ollama":
        return OllamaLocalProvider()
    return GeminiHostedProvider()


def get_provider_info() -> Dict[str, Any]:
    """Returns safe metadata about the active provider for UI display."""
    return get_active_provider().get_info()


def _parse_json_candidate(raw_text: str) -> Any:
    if not raw_text or not isinstance(raw_text, str) or not raw_text.strip():
        raise ValueError("Model returned an empty response.")

    cleaned = raw_text.strip()
    fence_match = CODE_FENCE_RE.search(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        first = cleaned.find("{")
        last = cleaned.rfind("}")
        if first != -1 and last > first:
            return json.loads(cleaned[first : last + 1])
        raise


def validate_output_structure(
    parsed: Any,
    required_keys: Optional[Iterable[str]] = None,
) -> None:
    """Validates that parsed model output is a dict/list and contains any required keys."""
    if not isinstance(parsed, (dict, list)):
        raise ValueError("Model output must be a JSON object or array.")
    if required_keys:
        if not isinstance(parsed, dict):
            raise ValueError("Expected a JSON object containing required fields.")
        missing = [k for k in required_keys if k not in parsed]
        if missing:
            raise ValueError(f"Missing required keys in model output: {', '.join(missing)}")


def generate_validated_json(
    provider: BaseLLMProvider,
    system_instruction: str,
    prompt: str,
    required_keys: Optional[Iterable[str]] = None,
    max_format_retries: int = 1,
    request_timeout: Optional[float] = None,
) -> Any:
    """
    Executes a prompt against `provider`, validates the JSON structure, and
    retries once (`max_format_retries=1`) if a model returns malformed output.
    Raises `MalformedModelOutputError` with a friendly message if all attempts fail.
    """
    attempts = max(1, 1 + max(0, max_format_retries))
    last_error: Optional[Exception] = None

    for attempt in range(1, attempts + 1):
        effective_prompt = prompt
        if attempt > 1:
            effective_prompt = (
                f"{prompt}\n\n"
                "IMPORTANT FORMAT CORRECTION: Your previous response was not valid JSON or missed required fields. "
                "Respond ONLY with a single valid JSON object matching the schema."
            )

        raw_text = provider.generate_raw(
            system_instruction=system_instruction,
            prompt=effective_prompt,
            request_timeout=request_timeout,
        )
        try:
            parsed = _parse_json_candidate(raw_text)
            validate_output_structure(parsed, required_keys=required_keys)
            return parsed
        except Exception as exc:
            last_error = exc
            logger.warning(
                f"Provider '{provider.provider_id}' returned malformed output on attempt {attempt}/{attempts}: {exc}"
            )

    raise MalformedModelOutputError(
        f"The AI model ({provider.display_name}) returned an unexpected response format after retrying. "
        "Please try again or switch to another model."
    ) from last_error
