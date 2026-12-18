"""
Google Gemini LLM Provider Implementation (#983).

Wraps the Google GenAI SDK (`google-genai`) behind the `LLMProvider` interface while
preserving full compatibility with `utils.gemini.get_gemini_client` (including existing
test monkeypatches) and `config.GEMINI_API_KEY` / `config.GEMINI_MODEL`.
"""

from __future__ import annotations

import concurrent.futures
import contextvars
import json
import logging
import os
from typing import Any, Callable, Dict, Iterator, Optional, TypeVar

import config
from utils.llm.base import LLMProvider, LLMRequest, LLMResponse, TokenUsage
from utils.llm.errors import AIAuthError, AITimeoutError, scrub_api_key

logger = logging.getLogger(__name__)

_PLACEHOLDER_KEY = "YOUR_GEMINI_API_KEY_HERE"
DEFAULT_GEMINI_REQUEST_TIMEOUT = 30.0
_T = TypeVar("_T")


def get_gemini_request_timeout(override: Optional[float] = None) -> float:
    """
    Resolves the request timeout (in seconds) for Gemini / AI calls (#1988).

    Checks explicit override first, then `GEMINI_REQUEST_TIMEOUT` env var / `config`.
    Falls back to 30.0 seconds if unset or non-positive.
    """
    if override is not None:
        try:
            val = float(override)
            if val > 0:
                return val
        except (TypeError, ValueError):
            pass

    env_val = os.getenv("GEMINI_REQUEST_TIMEOUT")
    if env_val is not None and str(env_val).strip():
        try:
            parsed = float(str(env_val).strip())
            if parsed > 0:
                return parsed
        except ValueError:
            pass

    for attr in ("GEMINI_REQUEST_TIMEOUT", "AI_REQUEST_TIMEOUT"):
        cfg_val = getattr(config, attr, None)
        if cfg_val is not None:
            try:
                parsed = float(cfg_val)
                if parsed > 0:
                    return parsed
            except (TypeError, ValueError):
                continue

    return DEFAULT_GEMINI_REQUEST_TIMEOUT


def run_with_timeout(
    fn: Callable[[], _T],
    timeout_seconds: Optional[float] = None,
    *,
    operation_name: str = "Gemini API",
) -> _T:
    """
    Executes `fn` under a bounded wall-clock deadline so a stalled or slow Gemini call
    never keeps a Flask/Gunicorn worker blocked indefinitely (#1988).
    """
    timeout_sec = get_gemini_request_timeout(timeout_seconds)
    ctx = contextvars.copy_context()
    executor = concurrent.futures.ThreadPoolExecutor(
        max_workers=1,
        thread_name_prefix="gemini_timeout_guard",
    )
    future = executor.submit(ctx.run, fn)
    try:
        return future.result(timeout=timeout_sec)
    except concurrent.futures.TimeoutError as exc:
        future.cancel()
        logger.warning(
            "%s request timed out after %.2fs; aborting hung call.",
            operation_name,
            timeout_sec,
        )
        raise AITimeoutError(
            f"{operation_name} request timed out after {timeout_sec:.2f}s",
            user_friendly_message=(
                f"The AI request timed out after {timeout_sec:g}s and the AI service is busy. "
                "Please try again in a moment."
            ),
        ) from exc
    finally:
        try:
            executor.shutdown(wait=False, cancel_futures=True)
        except TypeError:
            executor.shutdown(wait=False)


def build_configured_gemini_client(api_key: str, timeout: Optional[float] = None) -> Any:
    """
    Constructs a `google.genai.Client` configured with `HttpOptions(timeout=...)`
    when supported by the installed/mocked SDK (#1988).
    """
    from google import genai
    from google.genai import types

    timeout_sec = get_gemini_request_timeout(timeout)
    timeout_ms = int(timeout_sec * 1000)

    try:
        http_options = types.HttpOptions(timeout=timeout_ms)
        return genai.Client(api_key=api_key, http_options=http_options)
    except Exception as init_err:
        clean_init_err = scrub_api_key(str(init_err))
        logger.debug(
            "Falling back to standard genai.Client init without http_options (%s).",
            clean_init_err,
        )
        return genai.Client(api_key=api_key)


def build_gemini_client(timeout: Optional[float] = None) -> Any:
    """
    Constructs a live `google.genai.Client` using `config.GEMINI_API_KEY`.
    Raises `AIAuthError` if credentials are missing or left as template placeholders.
    """
    api_key = getattr(config, "GEMINI_API_KEY", "")
    if not api_key or api_key == _PLACEHOLDER_KEY:
        logger.error("GEMINI_API_KEY is not configured in .env file.")
        raise AIAuthError("Missing Gemini API Key. Please set GEMINI_API_KEY in your .env file.")

    try:
        from google import genai
        from google.genai import types
    except ImportError as imp_err:
        raise AIAuthError(
            "google-genai SDK is not installed. Install google-genai or configure another LLM_PROVIDER."
        ) from imp_err

    timeout_sec = get_gemini_request_timeout(timeout)
    timeout_ms = int(timeout_sec * 1000)

    try:
        http_options = types.HttpOptions(timeout=timeout_ms)
        return genai.Client(api_key=api_key, http_options=http_options)
    except Exception as init_err:
        clean_init_err = scrub_api_key(str(init_err))
        logger.warning(
            "Could not initialize genai.Client with http_options (%s); falling back to standard client init.",
            clean_init_err,
        )
        return genai.Client(api_key=api_key)


class GeminiProvider(LLMProvider):
    """Default LLM provider backed by Google Gemini (`google-genai` SDK)."""

    provider_name = "gemini"

    def __init__(
        self,
        model: Optional[str] = None,
        client_factory: Optional[Callable[[Optional[float]], Any]] = None,
    ):
        self._explicit_model = model
        self._client_factory = client_factory

    @property
    def default_model(self) -> str:
        return self._explicit_model or getattr(config, "GEMINI_MODEL", "gemini-2.5-flash")

    def is_configured(self) -> bool:
        api_key = getattr(config, "GEMINI_API_KEY", "") or ""
        return bool(api_key.strip()) and api_key.strip() != _PLACEHOLDER_KEY

    def _resolve_client(self, timeout: Optional[float] = None) -> Any:
        if self._client_factory is not None:
            try:
                return self._client_factory(timeout=timeout)
            except TypeError:
                return self._client_factory()

        # Delegate through `utils.gemini.get_gemini_client` when available so tests
        # monkeypatching `utils.gemini.get_gemini_client` work without changes.
        try:
            from utils import gemini as gemini_mod

            factory = getattr(gemini_mod, "get_gemini_client", build_gemini_client)
        except Exception:
            factory = build_gemini_client

        try:
            return factory(timeout=timeout)
        except TypeError:
            return factory()

    def _build_generate_config(
        self,
        request: LLMRequest,
        *,
        json_mode: bool,
    ) -> Any:
        timeout_sec = get_gemini_request_timeout(request.timeout)
        timeout_ms = int(timeout_sec * 1000)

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

        cfg_kwargs: Dict[str, Any] = {
            "system_instruction": request.system_instruction,
            "temperature": effective_temp,
            "top_p": effective_top_p,
        }
        if json_mode:
            cfg_kwargs["response_mime_type"] = "application/json"
            if request.schema_hint:
                cfg_kwargs["response_json_schema"] = request.schema_hint

        try:
            from google.genai import types

            if timeout_ms:
                try:
                    cfg_kwargs["http_options"] = types.HttpOptions(timeout=timeout_ms)
                except Exception:
                    pass
            try:
                return types.GenerateContentConfig(**cfg_kwargs)
            except Exception:
                # Fallback if older google-genai version rejects response_json_schema
                cfg_kwargs.pop("response_json_schema", None)
                return types.GenerateContentConfig(**cfg_kwargs)
        except ImportError:
            cfg_kwargs.pop("http_options", None)
            cfg_kwargs.pop("response_json_schema", None)
            return cfg_kwargs

    _BLOCKED_REASONS = frozenset(
        {
            "SAFETY",
            "RECITATION",
            "BLOCKLIST",
            "PROHIBITED_CONTENT",
            "SPII",
            "OTHER",
            "IMAGE_SAFETY",
            "IMAGE_PROHIBITED_CONTENT",
        }
    )

    @staticmethod
    def _normalize_reason(raw_reason: Any) -> str:
        if raw_reason is None:
            return ""
        name = getattr(raw_reason, "name", None)
        value = str(name if name is not None else raw_reason).strip().upper()
        if "." in value:
            value = value.rsplit(".", 1)[-1]
        return value

    @classmethod
    def _extract_response_text(cls, response: Any) -> str:
        """
        Safely extract text from a Gemini GenerateContentResponse, detecting
        prompt/candidate safety blocks before falling back to partial parts.
        """
        prompt_feedback = getattr(response, "prompt_feedback", None)
        block_reason = cls._normalize_reason(getattr(prompt_feedback, "block_reason", None))
        if block_reason and block_reason not in ("NONE", "BLOCK_REASON_UNSPECIFIED"):
            raise AIBadRequestError(
                f"Gemini response blocked before generation (block_reason={block_reason}).",
                user_friendly_message=(
                    "The AI model blocked this request due to content safety filters. "
                    "Please review your text and try again."
                ),
            )

        candidates = getattr(response, "candidates", None) or []
        first_candidate = candidates[0] if candidates else None
        finish_reason = cls._normalize_reason(getattr(first_candidate, "finish_reason", None))

        if finish_reason in cls._BLOCKED_REASONS:
            raise AIBadRequestError(
                f"Gemini response blocked by policy (finish_reason={finish_reason}).",
                user_friendly_message=(
                    "The AI model blocked part of the generated output due to safety filters. "
                    "Please adjust the input and try again."
                ),
            )

        try:
            direct_text = getattr(response, "text", None)
            if isinstance(direct_text, str) and direct_text:
                return direct_text
        except ValueError as val_err:
            raise AIBadRequestError(
                f"Gemini response text blocked/unavailable: {val_err}",
                user_friendly_message="The AI model blocked this response due to safety filters.",
            ) from val_err

        if first_candidate is not None:
            content = getattr(first_candidate, "content", None)
            parts = getattr(content, "parts", None) or []
            collected = []
            for part in parts:
                part_text = getattr(part, "text", None)
                if isinstance(part_text, str) and part_text:
                    collected.append(part_text)
            if collected:
                return "".join(collected)

        return ""

    @staticmethod
    def _extract_finish_reason(response: Any) -> str:
        """Extract normalized finish_reason from a Gemini response/chunk (#2001)."""
        candidates = getattr(response, "candidates", None) or []
        if not candidates:
            return ""
        return normalize_finish_reason(getattr(candidates[0], "finish_reason", None))

    @classmethod
    def _check_safety_blocks(cls, response: Any) -> None:
        prompt_feedback = getattr(response, "prompt_feedback", None)
        block_reason = normalize_finish_reason(getattr(prompt_feedback, "block_reason", None))
        if block_reason and block_reason not in ("NONE", "BLOCK_REASON_UNSPECIFIED"):
            raise AIBadRequestError(
                f"Gemini response blocked before generation (block_reason={block_reason}).",
                user_friendly_message=(
                    "The AI model blocked this request due to content safety filters."
                ),
            )
        finish_reason = cls._extract_finish_reason(response)
        if finish_reason in ("SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"):
            raise AIBadRequestError(
                f"Gemini response blocked by policy (finish_reason={finish_reason}).",
                user_friendly_message=(
                    "The AI model blocked this response due to content safety filters."
                ),
            )

    @staticmethod
    def _extract_usage(response: Any) -> TokenUsage:
        prompt_tokens = 0
        candidate_tokens = 0
        total_tokens = 0
        try:
            usage_meta = getattr(response, "usage_metadata", None)
            if usage_meta:
                prompt_tokens = getattr(usage_meta, "prompt_token_count", 0) or 0
                candidate_tokens = getattr(usage_meta, "candidates_token_count", 0) or 0
                total_tokens = getattr(usage_meta, "total_token_count", 0) or (
                    prompt_tokens + candidate_tokens
                )
        except Exception:
            pass
        return TokenUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=candidate_tokens,
            total_tokens=total_tokens,
        )

    def _prepare_prompt(self, request: LLMRequest) -> str:
        prompt = request.prompt
        if request.schema_hint and not isinstance(request.schema_hint, str):
            # Include schema hint compactly if SDK fallback drops response_json_schema
            try:
                from google.genai import types

                fields = getattr(types.GenerateContentConfig, "model_fields", {})
                if "response_json_schema" not in fields:
                    schema_str = json.dumps(request.schema_hint)
                    return f"{prompt}\n\nExpected JSON schema:\n{schema_str}"
            except Exception:
                pass
        return prompt

    def generate_text(self, request: LLMRequest) -> LLMResponse:
        model = request.model or self.default_model
        client = self._resolve_client(timeout=request.timeout)
        cfg = self._build_generate_config(request, json_mode=False)
        response = client.models.generate_content(
            model=model,
            contents=request.prompt,
            config=cfg,
        )
        raw_text = extract_gemini_response_text(response, provider_label="Gemini API")
        return LLMResponse(
            text=raw_text,
            usage=self._extract_usage(response),
            model=model,
            provider=self.provider_name,
            raw_response=response,
            finish_reason=finish_reason,
            truncated=is_truncated_finish_reason(finish_reason),
        )

    def generate_json(self, request: LLMRequest) -> LLMResponse:
        model = request.model or self.default_model
        client = self._resolve_client(timeout=request.timeout)
        cfg = self._build_generate_config(request, json_mode=True)
        effective_prompt = self._prepare_prompt(request)
        response = client.models.generate_content(
            model=model,
            contents=effective_prompt,
            config=cfg,
        )
        raw_text = extract_gemini_response_text(response, provider_label="Gemini API")
        return LLMResponse(
            text=raw_text,
            usage=self._extract_usage(response),
            model=model,
            provider=self.provider_name,
            raw_response=response,
            finish_reason=finish_reason,
            truncated=is_truncated_finish_reason(finish_reason),
        )

    def stream_text(self, request: LLMRequest) -> Iterator[str]:
        model = request.model or self.default_model
        client = self._resolve_client(timeout=request.timeout)
        cfg = self._build_generate_config(request, json_mode=True)
        stream = client.models.generate_content_stream(
            model=model,
            contents=request.prompt,
            config=cfg,
        )
        last_finish_reason = ""
        for chunk in stream:
            chunk_text = extract_gemini_response_text(
                chunk,
                allow_empty_chunk=True,
                provider_label="Gemini API",
            )
            if chunk_text:
                yield chunk_text
        if is_truncated_finish_reason(last_finish_reason):
            raise AIOutputTruncatedError(
                f"Gemini streaming response hit output token limit (finish_reason={last_finish_reason}).",
                finish_reason=last_finish_reason,
            )

    def health_check(self, timeout: Optional[float] = None) -> Dict[str, Any]:
        model_name = self.default_model
        if not self.is_configured():
            return {
                "provider": "Google Gemini",
                "model": model_name,
                "configured": False,
                "status": "degraded",
                "mode": "demo_fallback",
                "message": (
                    "Live Gemini API key is not configured. The platform is running with "
                    "deterministic scoring heuristics and synthetic demo mode."
                ),
            }

        client = self._resolve_client(timeout=timeout)
        if client is not None:
            return {
                "provider": "Google Gemini",
                "model": model_name,
                "configured": True,
                "status": "operational",
                "mode": "live",
                "message": "AI multi-agent coordinator and evaluators ready.",
            }
        return {
            "provider": "Google Gemini",
            "model": model_name,
            "configured": True,
            "status": "degraded",
            "mode": "demo_fallback",
            "message": "Client initialized in fallback mode.",
        }
