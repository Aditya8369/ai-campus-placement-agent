"""
OpenAI-Compatible HTTP LLM Provider (#983).

Implements `LLMProvider` over standard HTTP (`/v1/chat/completions`) using only Python's
standard library (`urllib.request`), making it compatible with OpenAI, Azure/compatible
gateways, Ollama (`http://localhost:11434/v1`), vLLM, LM Studio, Groq, and OpenRouter
without requiring extra third-party SDK packages.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Optional

import config
from utils.llm.base import (
    LLMProvider,
    LLMRequest,
    LLMResponse,
    TokenUsage,
    is_truncated_finish_reason,
    normalize_finish_reason,
)
from utils.llm.errors import AIAuthError, AIResponseFormatError

logger = logging.getLogger(__name__)

_DEFAULT_BASE_URL = "https://api.openai.com/v1"
_DEFAULT_MODEL = "gpt-4o-mini"
_PLACEHOLDER_KEYS = {"YOUR_OPENAI_API_KEY_HERE", "your_openai_api_key_here"}


def _is_local_endpoint(base_url: str) -> bool:
    try:
        parsed = urllib.parse.urlparse(base_url)
        host = (parsed.hostname or "").lower()
        return host in {"localhost", "127.0.0.1", "0.0.0.0", "::1", "ollama"}
    except Exception:
        return False


class OpenAICompatibleProvider(LLMProvider):
    """
    HTTP provider for OpenAI-compatible `/chat/completions` APIs.

    Environment / config settings:
    - `OPENAI_API_KEY` or `LLM_API_KEY` (optional for localhost servers like Ollama)
    - `OPENAI_BASE_URL` or `LLM_BASE_URL` (default: `https://api.openai.com/v1`)
    - `OPENAI_MODEL` or `LLM_MODEL` (default: `gpt-4o-mini`)
    """

    provider_name = "openai_compatible"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        http_opener: Optional[Callable[[urllib.request.Request, float], Any]] = None,
    ):
        self._explicit_api_key = api_key
        self._explicit_base_url = base_url
        self._explicit_model = model
        self._http_opener = http_opener

    @property
    def api_key(self) -> str:
        if self._explicit_api_key is not None:
            return self._explicit_api_key.strip()
        return (
            os.getenv("OPENAI_API_KEY", "")
            or os.getenv("LLM_API_KEY", "")
            or getattr(config, "OPENAI_API_KEY", "")
            or getattr(config, "LLM_API_KEY", "")
        ).strip()

    @property
    def base_url(self) -> str:
        raw = (
            self._explicit_base_url
            or os.getenv("OPENAI_BASE_URL", "")
            or os.getenv("LLM_BASE_URL", "")
            or getattr(config, "OPENAI_BASE_URL", "")
            or getattr(config, "LLM_BASE_URL", "")
            or _DEFAULT_BASE_URL
        )
        return raw.strip().rstrip("/")

    @property
    def default_model(self) -> str:
        return (
            self._explicit_model
            or os.getenv("OPENAI_MODEL", "")
            or os.getenv("LLM_MODEL", "")
            or getattr(config, "OPENAI_MODEL", "")
            or getattr(config, "LLM_MODEL", "")
            or _DEFAULT_MODEL
        ).strip()

    def is_configured(self) -> bool:
        key = self.api_key
        if key and key not in _PLACEHOLDER_KEYS:
            return True
        if _is_local_endpoint(self.base_url):
            return True
        allow_empty = os.getenv("LLM_ALLOW_EMPTY_API_KEY", "").lower() in ("1", "true", "yes")
        return allow_empty

    def _validate_auth(self) -> None:
        if not self.is_configured():
            raise AIAuthError(
                "Missing OpenAI-compatible API key. Set OPENAI_API_KEY (or LLM_API_KEY), "
                "or point OPENAI_BASE_URL/LLM_BASE_URL at a local model server.",
                user_friendly_message=(
                    "AI authentication failed. Please verify your OPENAI_API_KEY (or LLM_API_KEY) "
                    "configuration in your environment."
                ),
            )

    def _build_messages(
        self,
        request: LLMRequest,
        *,
        json_mode: bool,
    ) -> list[Dict[str, str]]:
        messages = []
        sys_parts = []
        if request.system_instruction:
            sys_parts.append(request.system_instruction.strip())
        if json_mode:
            sys_parts.append("Return ONLY valid JSON without markdown code fences or commentary.")
            if request.schema_hint:
                try:
                    schema_text = (
                        request.schema_hint
                        if isinstance(request.schema_hint, str)
                        else json.dumps(request.schema_hint)
                    )
                    sys_parts.append(f"Expected JSON schema: {schema_text}")
                except Exception:
                    pass
        if sys_parts:
            messages.append({"role": "system", "content": "\n\n".join(sys_parts)})
        messages.append({"role": "user", "content": request.prompt})
        return messages

    def _send_chat_completion(
        self,
        request: LLMRequest,
        *,
        json_mode: bool,
    ) -> LLMResponse:
        self._validate_auth()

        model = request.model or self.default_model
        timeout_sec = (
            float(request.timeout)
            if request.timeout is not None
            else float(getattr(config, "AI_REQUEST_TIMEOUT", 30.0))
        )

        effective_temp = (
            float(request.temperature)
            if request.temperature is not None
            else float(getattr(config, "AI_TEMPERATURE", getattr(config, "GEMINI_TEMPERATURE", 0.0)))
        )
        effective_top_p = (
            float(request.top_p)
            if request.top_p is not None
            else float(getattr(config, "AI_TOP_P", getattr(config, "GEMINI_TOP_P", 0.1)))
        )

        payload: Dict[str, Any] = {
            "model": model,
            "messages": self._build_messages(request, json_mode=json_mode),
            "temperature": effective_temp,
            "top_p": effective_top_p,
        }
        if json_mode:
            if isinstance(request.schema_hint, dict) and (
                "properties" in request.schema_hint or request.schema_hint.get("type") == "object"
            ):
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "structured_response",
                        "schema": request.schema_hint,
                    },
                }
            else:
                payload["response_format"] = {"type": "json_object"}

        endpoint = f"{self.base_url}/chat/completions"
        headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        key = self.api_key
        if key and key not in _PLACEHOLDER_KEYS:
            headers["Authorization"] = f"Bearer {key}"

        body_bytes = json.dumps(payload).encode("utf-8")
        http_req = urllib.request.Request(
            endpoint,
            data=body_bytes,
            headers=headers,
            method="POST",
        )

        if self._http_opener is not None:
            raw_resp = self._http_opener(http_req, timeout_sec)
            if isinstance(raw_resp, (bytes, str)):
                raw_json_str = raw_resp.decode("utf-8") if isinstance(raw_resp, bytes) else raw_resp
            elif hasattr(raw_resp, "read"):
                raw_json_str = raw_resp.read().decode("utf-8")
            elif isinstance(raw_resp, dict):
                raw_json_str = json.dumps(raw_resp)
            else:
                raise AIResponseFormatError("Unexpected response object from OpenAI-compatible HTTP transport.")
        else:
            with urllib.request.urlopen(http_req, timeout=timeout_sec) as resp:
                raw_json_str = resp.read().decode("utf-8")

        try:
            data = json.loads(raw_json_str)
        except json.JSONDecodeError as exc:
            raise AIResponseFormatError(
                f"OpenAI-compatible endpoint returned non-JSON HTTP body: {exc}"
            ) from exc

        choices = data.get("choices") or []
        if not choices or not isinstance(choices, list):
            raise AIResponseFormatError("OpenAI-compatible response contained no choices.")

        message = choices[0].get("message") or {}
        finish_reason = normalize_finish_reason(choices[0].get("finish_reason"))
        content = message.get("content", "")
        if isinstance(content, list):
            # Support multi-part content blocks returned by some gateways
            content = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in content
            )

        usage_raw = data.get("usage") or {}
        prompt_tokens = int(usage_raw.get("prompt_tokens") or 0)
        completion_tokens = int(usage_raw.get("completion_tokens") or 0)
        total_tokens = int(usage_raw.get("total_tokens") or (prompt_tokens + completion_tokens))

        return LLMResponse(
            text=str(content or ""),
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            ),
            model=str(data.get("model") or model),
            provider=self.provider_name,
            raw_response=data,
            finish_reason=finish_reason,
            truncated=is_truncated_finish_reason(finish_reason),
        )

    def generate_text(self, request: LLMRequest) -> LLMResponse:
        return self._send_chat_completion(request, json_mode=False)

    def generate_json(self, request: LLMRequest) -> LLMResponse:
        return self._send_chat_completion(request, json_mode=True)

    def health_check(self, timeout: Optional[float] = None) -> Dict[str, Any]:
        configured = self.is_configured()
        return {
            "provider": "OpenAI-Compatible HTTP",
            "model": self.default_model,
            "configured": configured,
            "status": "operational" if configured else "degraded",
            "mode": "live" if configured else "demo_fallback",
            "message": (
                "OpenAI-compatible provider configured and ready."
                if configured
                else "API key not configured for remote OpenAI-compatible endpoint."
            ),
        }
