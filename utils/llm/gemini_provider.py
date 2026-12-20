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
import types as _py_types
from typing import Any, Callable, Dict, Iterator, Optional, TypeVar

import config
from utils.llm.base import (
    LLMProvider,
    LLMRequest,
    LLMResponse,
    TokenUsage,
    is_truncated_finish_reason,
    normalize_finish_reason,
)
from utils.llm.errors import (
    AIAuthError,
    AIBlockedResponseError,
    AIEmptyResponseError,
    AIOutputTruncatedError,
    AITimeoutError,
    scrub_api_key,
)

logger = logging.getLogger(__name__)

_PLACEHOLDER_KEY = "YOUR_GEMINI_API_KEY_HERE"
DEFAULT_GEMINI_REQUEST_TIMEOUT = 30.0
_T = TypeVar("_T")
_MISSING = object()
_UNSPECIFIED_REASONS = {
    "",
    "NONE",
    "UNSPECIFIED",
    "BLOCK_REASON_UNSPECIFIED",
    "FINISH_REASON_UNSPECIFIED",
    "0",
}
_BLOCKED_FINISH_REASONS = {
    "SAFETY",
    "RECITATION",
    "PROHIBITED_CONTENT",
    "BLOCKLIST",
    "SPII",
    "IMAGE_SAFETY",
    "IMAGE_PROHIBITED_CONTENT",
    "MALFORMED_FUNCTION_CALL",
}


def _normalize_reason(value: Any) -> str:
    if value is None:
        return ""
    raw = getattr(value, "name", None)
    if not raw:
        raw = getattr(value, "value", value)
    text = str(raw).strip()
    if "." in text:
        text = text.split(".")[-1].strip()
    return text.upper()


def inspect_gemini_response(response: Any) -> Dict[str, Any]:
    """
    Inspects candidate and safety-feedback metadata BEFORE reading `response.text` (#1987).
    Returns a metadata dict with `status` in {'ok', 'blocked', 'empty', 'check_text'}.
    """
    if response is None:
        return {"status": "empty", "reason": "no response object", "candidate_count": 0, "parts_text": ""}

    candidates_attr = getattr(response, "candidates", _MISSING)
    cand_count: Optional[int] = (
        len(candidates_attr)
        if candidates_attr is not _MISSING and candidates_attr is not None
        else (0 if candidates_attr is None else None)
    )

    prompt_feedback = getattr(response, "prompt_feedback", None)
    if prompt_feedback is not None:
        block_reason = _normalize_reason(getattr(prompt_feedback, "block_reason", None))
        if block_reason and block_reason not in _UNSPECIFIED_REASONS:
            return {
                "status": "blocked",
                "reason": f"prompt block_reason={block_reason}",
                "candidate_count": cand_count,
                "parts_text": "",
            }

    if candidates_attr is not _MISSING:
        if candidates_attr is None or len(candidates_attr) == 0:
            return {
                "status": "empty",
                "reason": "no candidates returned",
                "candidate_count": 0,
                "parts_text": "",
            }

        first_candidate = candidates_attr[0]
        finish_reason = _normalize_reason(getattr(first_candidate, "finish_reason", None))
        if finish_reason and (
            finish_reason in _BLOCKED_FINISH_REASONS
            or any(tok in finish_reason for tok in ("SAFETY", "BLOCK", "PROHIBITED", "RECITATION", "SPII"))
        ):
            return {
                "status": "blocked",
                "reason": f"candidate finish_reason={finish_reason}",
                "candidate_count": len(candidates_attr),
                "parts_text": "",
            }

        content = getattr(first_candidate, "content", _MISSING)
        if content is None:
            return {
                "status": "empty",
                "reason": f"empty candidate content (finish_reason={finish_reason or 'UNSPECIFIED'})",
                "candidate_count": len(candidates_attr),
                "parts_text": "",
            }

        if content is not _MISSING:
            parts = getattr(content, "parts", _MISSING)
            if parts is not _MISSING:
                if parts is None or len(parts) == 0:
                    return {
                        "status": "empty",
                        "reason": f"candidate content has no parts (finish_reason={finish_reason or 'UNSPECIFIED'})",
                        "candidate_count": len(candidates_attr),
                        "parts_text": "",
                    }
                collected = [
                    str(getattr(part, "text"))
                    for part in parts
                    if getattr(part, "text", None) is not None
                ]
                joined = "".join(collected)
                if not joined.strip():
                    return {
                        "status": "empty",
                        "reason": "candidate content parts contain empty text",
                        "candidate_count": len(candidates_attr),
                        "parts_text": "",
                    }
                return {
                    "status": "ok",
                    "reason": "ok",
                    "candidate_count": len(candidates_attr),
                    "parts_text": joined,
                }

    return {
        "status": "check_text",
        "reason": "fallback_text_attribute",
        "candidate_count": cand_count,
        "parts_text": "",
    }


def extract_gemini_response_text(
    response: Any,
    *,
    allow_empty_chunk: bool = False,
    provider_label: str = "Gemini API",
) -> str:
    """Safely validates and extracts text from a Gemini response (#1987)."""
    info = inspect_gemini_response(response)
    status = info["status"]

    if status == "blocked":
        logger.warning(
            "%s response blocked (%s; candidates=%s).",
            provider_label,
            info["reason"],
            info["candidate_count"],
        )
        raise AIBlockedResponseError(
            block_reason=info["reason"],
            provider_label=provider_label,
        )

    if status == "empty":
        if allow_empty_chunk:
            return ""
        logger.warning(
            "%s returned an empty response (%s; candidates=%s).",
            provider_label,
            info["reason"],
            info["candidate_count"],
        )
        raise AIEmptyResponseError(
            reason=info["reason"],
            provider_label=provider_label,
        )

    if status == "ok":
        return str(info["parts_text"])

    try:
        raw_text = getattr(response, "text", None)
    except ValueError as val_err:
        err_msg = scrub_api_key(str(val_err))
        err_lower = err_msg.lower()
        if any(tok in err_lower for tok in ("safety", "block", "prohibited", "recitation")):
            logger.warning("%s response blocked when accessing text: %s", provider_label, err_msg)
            raise AIBlockedResponseError(
                block_reason=err_msg,
                provider_label=provider_label,
            ) from val_err
        logger.warning("%s returned an empty response when accessing text: %s", provider_label, err_msg)
        raise AIEmptyResponseError(
            reason=err_msg,
            provider_label=provider_label,
        ) from val_err

    if raw_text is None or not str(raw_text).strip():
        if allow_empty_chunk:
            return ""
        logger.warning("%s returned an empty text payload.", provider_label)
        raise AIEmptyResponseError(
            reason="blank text",
            provider_label=provider_label,
        )

    return str(raw_text)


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


_STUB_PROVIDER_NAMES = frozenset({"fake", "stub", "mock", "test", "offline", "deterministic"})


def _is_stub_mode_configured() -> bool:
    """Return True when configuration selects the deterministic offline AI stub."""
    for env_key in ("AI_STUB_ENABLED", "USE_AI_STUB"):
        raw_flag = os.getenv(env_key)
        if raw_flag is not None and raw_flag.strip().lower() in ("1", "true", "yes", "on"):
            return True

    raw_provider = (
        os.getenv("LLM_PROVIDER")
        or os.getenv("AI_PROVIDER")
        or ""
    ).strip().lower()
    if raw_provider in _STUB_PROVIDER_NAMES:
        return True

    try:
        from flask import current_app, has_app_context

        if has_app_context():
            flag = current_app.config.get("AI_STUB_ENABLED") or current_app.config.get("USE_AI_STUB")
            if isinstance(flag, bool) and flag:
                return True
            if isinstance(flag, str) and flag.strip().lower() in ("1", "true", "yes", "on"):
                return True
            app_prov = str(
                current_app.config.get("LLM_PROVIDER")
                or current_app.config.get("AI_PROVIDER")
                or ""
            ).strip().lower()
            if app_prov in _STUB_PROVIDER_NAMES:
                return True
    except Exception:
        pass

    if getattr(config, "AI_STUB_ENABLED", False):
        return True
    cfg_prov = str(
        getattr(config, "LLM_PROVIDER", "") or getattr(config, "AI_PROVIDER", "")
    ).strip().lower()
    return cfg_prov in _STUB_PROVIDER_NAMES


class StubGeminiResponse:
    """Minimal google-genai GenerateContentResponse-compatible stub wrapper."""

    def __init__(self, text: str) -> None:
        self.text = text
        part = _py_types.SimpleNamespace(text=text)
        self.candidates = [] if not text else [{"content": {"parts": [part]}}]
        self.usage_metadata = None


class _StubGeminiModels:
    def __init__(self) -> None:
        from utils.llm.fake_provider import FakeLLMProvider

        self._provider = FakeLLMProvider()

    def generate_content(self, *, model: str = "fake-llm-v1", contents: Any = "", config: Any = None, **_: Any):
        from utils.llm.base import LLMRequest

        sys_instr = getattr(config, "system_instruction", "") if config is not None else ""
        mime = getattr(config, "response_mime_type", "") if config is not None else ""
        req = LLMRequest(
            prompt=str(contents or ""),
            system_instruction=str(sys_instr or ""),
            model=model,
            feature="analysis",
        )
        if str(mime).lower() == "application/json":
            resp = self._provider.generate_json(req)
        else:
            resp = self._provider.generate_text(req)
        return StubGeminiResponse(resp.text)

    def generate_content_stream(self, **kwargs: Any):
        yield self.generate_content(**kwargs)


class StubGeminiClient:
    """Deterministic stub client matching `google.genai.Client` for config-driven testing."""

    def __init__(self) -> None:
        self.models = _StubGeminiModels()


def build_gemini_client(timeout: Optional[float] = None) -> Any:
    """
    Constructs a live `google.genai.Client` using `config.GEMINI_API_KEY`, or
    returns `StubGeminiClient` when deterministic stub mode is enabled in configuration.
    Raises `AIAuthError` if credentials are missing or left as template placeholders.
    """
    if _is_stub_mode_configured():
        return StubGeminiClient()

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
        if self._explicit_model:
            return self._explicit_model
        env_model = os.getenv("GEMINI_MODEL", "").strip()
        if env_model:
            return env_model
        return getattr(config, "GEMINI_MODEL", "gemini-2.5-flash")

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
            if request.schema_hint and isinstance(request.schema_hint, dict):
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
                # Fallback if google-genai rejects response_json_schema: try response_schema, then MIME-only.
                if "response_json_schema" in cfg_kwargs:
                    schema_val = cfg_kwargs.pop("response_json_schema")
                    try:
                        return types.GenerateContentConfig(response_schema=schema_val, **cfg_kwargs)
                    except Exception:
                        pass
                return types.GenerateContentConfig(**cfg_kwargs)
        except ImportError:
            cfg_kwargs.pop("http_options", None)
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

    @staticmethod
    def _config_has_schema(cfg: Any) -> bool:
        if isinstance(cfg, dict):
            return bool(cfg.get("response_json_schema") or cfg.get("response_schema"))
        for attr in ("response_json_schema", "response_schema"):
            val = getattr(cfg, attr, None)
            if isinstance(val, dict) and val:
                return True
            if val is not None and not hasattr(val, "_mock_return_value"):
                return True
        return False

    def _prepare_prompt(self, request: LLMRequest, cfg: Any = None) -> str:
        prompt = request.prompt
        if request.schema_hint and not isinstance(request.schema_hint, str):
            if cfg is not None:
                if self._config_has_schema(cfg):
                    return prompt
                schema_str = json.dumps(request.schema_hint)
                return f"{prompt}\n\nExpected JSON schema:\n{schema_str}"
            # Standalone fallback when called without a built config object
            try:
                from google.genai import types

                fields = getattr(types.GenerateContentConfig, "model_fields", {})
                if "response_json_schema" not in fields and "response_schema" not in fields:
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
        finish_reason = self._extract_finish_reason(response)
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
        effective_prompt = self._prepare_prompt(request, cfg=cfg)
        response = client.models.generate_content(
            model=model,
            contents=effective_prompt,
            config=cfg,
        )
        finish_reason = self._extract_finish_reason(response)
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
        effective_prompt = self._prepare_prompt(request, cfg=cfg)
        stream = client.models.generate_content_stream(
            model=model,
            contents=effective_prompt,
            config=cfg,
        )
        last_finish_reason = ""
        for chunk in stream:
            chunk_finish = self._extract_finish_reason(chunk)
            if chunk_finish:
                last_finish_reason = chunk_finish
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
