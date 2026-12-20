"""
Shared LLM Provider Registry & Resilient Execution Layer (#983).

Centralizes cross-cutting concerns across all LLM providers:
- Environment-based provider selection (`LLM_PROVIDER` / `AI_PROVIDER`) and registration
- PII redaction before sending prompts
- Exponential backoff with jitter retries on transient errors
- Request timeout propagation
- Normalized token usage extraction, DB cost logging, and AI call metrics
- Structured JSON extraction, truncated JSON repair, and output sensitivity redaction
- Unified mapping from any provider exception to canonical `AIAnalysisError` subclasses
"""

from __future__ import annotations

import contextlib
import contextvars
import json
import logging
import os
import random
import re
import time
from typing import Any, Callable, Dict, Generator, Iterator, List, Optional, Set, Tuple, Union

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
    AIAnalysisError,
    AIBadRequestError,
    AIBlockedResponseError,
    AIEmptyResponseError,
    AIResponseFormatError,
    AITimeoutError,
    _AISecretScrubFilter,
    classify_provider_error,
    scrub_api_key,
)
from utils.llm.fake_provider import FakeLLMProvider
from utils.llm.gemini_provider import (
    GeminiProvider,
    get_gemini_request_timeout,
    run_with_timeout,
)
from utils.llm.openai_provider import OpenAICompatibleProvider

logger = logging.getLogger(__name__)
logger.addFilter(_AISecretScrubFilter())

# ==============================================================================
# Provider Registry & Selection (#983)
# ==============================================================================

ProviderFactory = Callable[[], LLMProvider]
_PROVIDER_REGISTRY: Dict[str, ProviderFactory] = {}

_active_provider_override: contextvars.ContextVar[Optional[LLMProvider]] = contextvars.ContextVar(
    "active_llm_provider_override",
    default=None,
)
_global_provider_override: Optional[LLMProvider] = None
_last_used_model_var: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "last_used_llm_model",
    default=None,
)
_last_generation_info_var: contextvars.ContextVar[Optional[Dict[str, Any]]] = contextvars.ContextVar(
    "last_llm_generation_info",
    default=None,
)


def get_last_used_model() -> Optional[str]:
    """Return the model identifier used by the most recent LLM invocation (#1999, #2076)."""
    return _last_used_model_var.get()


def get_last_generation_info() -> Dict[str, Any]:
    """Return metadata for the most recent successful LLM call (model, primary_model, fallback_used, models_tried)."""
    info = _last_generation_info_var.get()
    return dict(info) if isinstance(info, dict) else {}


def clear_last_used_model() -> None:
    """Reset per-context last-used model provenance before invoking a new generation."""
    _last_used_model_var.set(None)
    _last_generation_info_var.set(None)


def parse_model_list(raw_models: Any) -> List[str]:
    """
    Normalize a comma/whitespace/newline-separated string or iterable of model names
    into an ordered, deduplicated list of non-empty model identifiers (#2076).
    """
    if raw_models is None:
        return []
    if isinstance(raw_models, str):
        tokens = re.split(r"[,;\r\n]+", raw_models)
    elif isinstance(raw_models, (list, tuple, set)):
        tokens = [str(item or "") for item in raw_models]
    else:
        try:
            tokens = [str(item or "") for item in list(raw_models)]
        except Exception:
            tokens = [str(raw_models)]

    seen: Set[str] = set()
    ordered: List[str] = []
    for token in tokens:
        clean = str(token or "").strip()
        if clean and clean not in seen:
            seen.add(clean)
            ordered.append(clean)
    return ordered


def _first_non_empty_setting(env_names: Tuple[str, ...], config_names: Tuple[str, ...]) -> Any:
    for env_key in env_names:
        val = os.getenv(env_key)
        if val is not None and str(val).strip():
            return str(val).strip()
    for cfg_key in config_names:
        val = getattr(config, cfg_key, None)
        if val is not None and (isinstance(val, (list, tuple)) or str(val).strip()):
            return val
    return ""


def get_configured_model_list(
    *,
    primary_model: Optional[str] = None,
    models: Optional[Any] = None,
    fallback_models: Optional[Any] = None,
    allow_fallback: bool = True,
    provider: Optional[LLMProvider] = None,
) -> List[str]:
    """
    Resolve the ordered list of model identifiers to attempt (#2076).

    Precedence:
    1. Explicit `models` argument (ordered list or comma-separated string).
    2. Environment/config ordered list (`GEMINI_MODELS`, `GEMINI_MODEL_LIST`, `AI_MODELS`, `AI_MODEL_LIST`)
       filtered/anchored to `primary_model` when supplied.
    3. Single active primary model (`primary_model` or `provider.default_model`).
    Appends configured fallbacks (`fallback_models` arg or `GEMINI_FALLBACK_MODELS`/`AI_FALLBACK_MODELS`)
    when `allow_fallback=True`, preserving order and removing duplicates.
    """
    active_provider = provider or get_provider()
    pname = _normalize_provider_name(getattr(active_provider, "provider_name", "gemini"))
    clean_primary = str(primary_model or "").strip()
    explicit_models = parse_model_list(models) if models is not None else []

    if explicit_models:
        if clean_primary and clean_primary not in explicit_models:
            ordered = [clean_primary] + explicit_models
        elif clean_primary and clean_primary in explicit_models:
            idx = explicit_models.index(clean_primary)
            ordered = explicit_models[idx:]
        else:
            ordered = explicit_models
    else:
        if pname == "gemini":
            ordered_env_keys = ("GEMINI_MODELS", "GEMINI_MODEL_LIST", "AI_MODELS", "AI_MODEL_LIST")
            ordered_cfg_keys = ("GEMINI_MODELS", "GEMINI_MODEL_LIST", "AI_MODELS", "AI_MODEL_LIST")
            fallback_env_keys = ("GEMINI_FALLBACK_MODELS", "AI_FALLBACK_MODELS")
            fallback_cfg_keys = ("GEMINI_FALLBACK_MODELS", "AI_FALLBACK_MODELS")
        elif pname == "fake":
            ordered_env_keys = ("AI_MODELS", "AI_MODEL_LIST", "GEMINI_MODELS", "GEMINI_MODEL_LIST")
            ordered_cfg_keys = ("AI_MODELS", "AI_MODEL_LIST", "GEMINI_MODELS", "GEMINI_MODEL_LIST")
            fallback_env_keys = ("AI_FALLBACK_MODELS", "GEMINI_FALLBACK_MODELS")
            fallback_cfg_keys = ("AI_FALLBACK_MODELS", "GEMINI_FALLBACK_MODELS")
        else:
            ordered_env_keys = ("AI_MODELS", "AI_MODEL_LIST", "OPENAI_MODELS")
            ordered_cfg_keys = ("AI_MODELS", "AI_MODEL_LIST", "OPENAI_MODELS")
            fallback_env_keys = ("AI_FALLBACK_MODELS",)
            fallback_cfg_keys = ("AI_FALLBACK_MODELS",)

        env_ordered = parse_model_list(_first_non_empty_setting(ordered_env_keys, ordered_cfg_keys))
        if env_ordered:
            if clean_primary:
                if clean_primary in env_ordered:
                    ordered = env_ordered[env_ordered.index(clean_primary) :]
                else:
                    ordered = [clean_primary] + env_ordered
            else:
                ordered = env_ordered
        else:
            base_model = clean_primary or active_provider.default_model
            ordered = [base_model] if base_model else []

        if allow_fallback:
            if fallback_models is not None:
                extra_fallbacks = parse_model_list(fallback_models)
            else:
                extra_fallbacks = parse_model_list(
                    _first_non_empty_setting(fallback_env_keys, fallback_cfg_keys)
                )
            for fb in extra_fallbacks:
                if fb not in ordered:
                    ordered.append(fb)
        else:
            ordered = ordered[:1]

    if not allow_fallback:
        ordered = ordered[:1]

    if not ordered:
        fallback_default = active_provider.default_model or "gemini-2.5-flash"
        ordered = [fallback_default]
    return ordered

STANDARD_ANALYSIS_SECTIONS: List[str] = [
    "resume_analysis",
    "job_match",
    "skill_gap",
    "learning_roadmap",
    "interview_questions",
    "overall_recommendation_summary",
]


def _normalize_provider_name(name: str) -> str:
    return (name or "").strip().lower().replace("-", "_").replace(" ", "_")


def register_provider(name: str, factory: ProviderFactory, aliases: Optional[List[str]] = None) -> None:
    """Register an LLMProvider factory under a primary name and optional aliases."""
    key = _normalize_provider_name(name)
    if not key:
        raise ValueError("Provider name cannot be empty.")
    _PROVIDER_REGISTRY[key] = factory
    for alias in aliases or []:
        alias_key = _normalize_provider_name(alias)
        if alias_key:
            _PROVIDER_REGISTRY[alias_key] = factory


def get_registered_providers() -> List[str]:
    """Return sorted list of unique registered provider keys."""
    return sorted(_PROVIDER_REGISTRY.keys())


def _register_builtin_providers() -> None:
    register_provider("gemini", GeminiProvider, aliases=["google", "google_gemini"])
    register_provider(
        "openai_compatible",
        OpenAICompatibleProvider,
        aliases=["openai", "local", "ollama"],
    )
    register_provider(
        "fake",
        FakeLLMProvider,
        aliases=["mock", "test", "offline", "stub", "deterministic"],
    )


_register_builtin_providers()


def _is_stub_config_enabled() -> bool:
    """Return True when deterministic AI stub mode is enabled via env, Flask config, or config module."""
    for env_key in ("AI_STUB_ENABLED", "USE_AI_STUB"):
        raw = os.getenv(env_key)
        if raw is not None and raw.strip() != "":
            return raw.strip().lower() in ("1", "true", "yes", "on")
    try:
        from flask import current_app, has_app_context

        if has_app_context():
            for cfg_key in ("AI_STUB_ENABLED", "USE_AI_STUB"):
                if cfg_key in current_app.config:
                    val = current_app.config.get(cfg_key)
                    if isinstance(val, bool):
                        return val
                    return str(val).strip().lower() in ("1", "true", "yes", "on")
    except Exception:
        pass
    return bool(getattr(config, "AI_STUB_ENABLED", False))


def get_configured_provider_name() -> str:
    """
    Resolve active provider name from stub flags, Flask app config,
    environment (`LLM_PROVIDER`, `AI_PROVIDER`), or `config.LLM_PROVIDER`,
    defaulting to `'gemini'`.
    """
    if _is_stub_config_enabled():
        return "fake"

    app_cfg_provider = ""
    try:
        from flask import current_app, has_app_context

        if has_app_context():
            app_cfg_provider = str(
                current_app.config.get("LLM_PROVIDER")
                or current_app.config.get("AI_PROVIDER")
                or ""
            ).strip()
    except Exception:
        app_cfg_provider = ""

    raw = (
        app_cfg_provider
        or os.getenv("LLM_PROVIDER")
        or os.getenv("AI_PROVIDER")
        or getattr(config, "LLM_PROVIDER", "")
        or getattr(config, "AI_PROVIDER", "")
        or "gemini"
    )
    return _normalize_provider_name(raw)


def set_active_provider(provider: Optional[LLMProvider]) -> None:
    """Set or clear a process-wide LLMProvider override (useful in tests and CLI scripts)."""
    global _global_provider_override
    _global_provider_override = provider


@contextlib.contextmanager
def use_provider(provider: LLMProvider) -> Iterator[LLMProvider]:
    """Context manager temporarily overriding the active LLMProvider cleanly."""
    token = _active_provider_override.set(provider)
    try:
        yield provider
    finally:
        _active_provider_override.reset(token)


def get_provider(name: Optional[str] = None) -> LLMProvider:
    """
    Instantiate and return an `LLMProvider` by name, or return the configured active provider.
    Raises `AIBadRequestError` if an unknown provider name is configured.
    """
    if name is None:
        ctx_override = _active_provider_override.get()
        if ctx_override is not None:
            return ctx_override
        if _global_provider_override is not None:
            return _global_provider_override
        target_name = get_configured_provider_name()
    else:
        target_name = _normalize_provider_name(name)

    factory = _PROVIDER_REGISTRY.get(target_name)
    if factory is None:
        available = ", ".join(get_registered_providers())
        raise AIBadRequestError(
            f"Unknown LLM provider '{target_name}'. Supported providers: {available}.",
            user_friendly_message="Configured AI provider is unrecognized. Please contact the administrator.",
        )
    return factory()


def is_ai_configured(provider: Optional[LLMProvider] = None) -> bool:
    """Check whether the active (or given) LLM provider is configured and ready."""
    try:
        resolved = provider or get_provider()
        return bool(resolved.is_configured())
    except Exception:
        return False


# ==============================================================================
# Shared Backoff, JSON Extraction, Telemetry & Redaction Helpers
# ==============================================================================

def calculate_backoff_delay(
    attempt: int,
    initial_delay: Optional[float] = None,
    backoff_factor: Optional[float] = None,
    max_delay: Optional[float] = None,
    use_jitter: Optional[bool] = None,
) -> float:
    """
    Calculates exponential backoff delay with jitter for a retry attempt (1-indexed).
    Formula: min(max_delay, initial_delay * (backoff_factor ** (attempt - 1))) + jitter
    """
    init_d = initial_delay if initial_delay is not None else getattr(config, "GEMINI_RETRY_INITIAL_DELAY", 1.0)
    factor = backoff_factor if backoff_factor is not None else getattr(config, "GEMINI_RETRY_BACKOFF_FACTOR", 2.0)
    max_d = max_delay if max_delay is not None else getattr(config, "GEMINI_RETRY_MAX_DELAY", 10.0)
    jitter_flag = use_jitter if use_jitter is not None else getattr(config, "GEMINI_RETRY_JITTER", True)

    exponent = max(0, attempt - 1)
    base_delay = min(max_d, init_d * (factor ** exponent))

    if jitter_flag and base_delay > 0:
        jitter_val = random.uniform(0.0, max(0.05, 0.25 * base_delay))
        return min(max_d, base_delay + jitter_val)
    return base_delay


def extract_json_string(text: str) -> str:
    """
    Cleans markdown code fences, strips conversational preambles/postambles,
    and returns the isolated JSON string.
    """
    if not text:
        return ""

    cleaned = text.strip().lstrip("\ufeff")

    # Fast path for strict JSON responses
    if cleaned.startswith("{") or cleaned.startswith("["):
        try:
            json.loads(cleaned)
            return cleaned
        except Exception:
            pass

    decoder = json.JSONDecoder()
    fence_pattern = r"```(?:json)?\s*([\s\S]*?)\s*```"
    fallback_fenced = ""
    for match in re.finditer(fence_pattern, cleaned, flags=re.IGNORECASE):
        candidate = match.group(1).strip()
        if not candidate:
            continue
        if (candidate.startswith("{") and candidate.endswith("}")) or (
            candidate.startswith("[") and candidate.endswith("]")
        ):
            try:
                json.loads(candidate)
                return candidate
            except Exception:
                if not fallback_fenced:
                    fallback_fenced = candidate
        else:
            # Handle fenced block with extra prose around the JSON payload
            for idx, ch in enumerate(candidate):
                if ch in "{[":
                    try:
                        parsed, end_idx = decoder.raw_decode(candidate, idx)
                        if isinstance(parsed, (dict, list)):
                            return candidate[idx:end_idx].strip()
                    except Exception:
                        continue

    # Decode first valid JSON object/array even when surrounded by commentary containing braces
    for idx, ch in enumerate(cleaned):
        if ch in "{[":
            try:
                parsed, end_idx = decoder.raw_decode(cleaned, idx)
                if isinstance(parsed, (dict, list)):
                    return cleaned[idx:end_idx].strip()
            except Exception:
                continue

    if fallback_fenced:
        return fallback_fenced

    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        return cleaned[first_brace : last_brace + 1].strip()

    first_bracket = cleaned.find("[")
    last_bracket = cleaned.rfind("]")
    if first_bracket != -1 and last_bracket > first_bracket:
        return cleaned[first_bracket : last_bracket + 1].strip()

    return cleaned


def _resolve_effective_agent(agent_name: Optional[str], effective_feature: str) -> str:
    """Resolve logical agent name explicitly, from ContextVar, stack frame, or feature."""
    clean = (agent_name or "").strip().lower()
    if clean:
        return clean
    try:
        from utils.ai_metrics import get_current_ai_agent

        ctx_agent = get_current_ai_agent()
        if ctx_agent:
            return ctx_agent
    except Exception:
        pass
    try:
        import inspect

        for frame_info in inspect.stack()[2:12]:
            mod = inspect.getmodule(frame_info.frame)
            mod_name = getattr(mod, "__name__", "") or ""
            if mod_name.startswith("agents."):
                return mod_name.split(".", 1)[1].lower()
    except Exception:
        pass
    return effective_feature or "general"


def _resolve_effective_feature(feature: Optional[str]) -> str:
    effective_feature = (feature or "").strip().lower()
    if not effective_feature:
        try:
            from utils.ai_metrics import get_current_ai_feature

            effective_feature = get_current_ai_feature() or "analysis"
        except Exception:
            effective_feature = "analysis"
    return effective_feature


def _apply_pii_redaction(prompt: str) -> str:
    if not getattr(config, "ENABLE_PII_REDACTION", True):
        return prompt
    try:
        from utils.pii_redactor import redact_pii

        return redact_pii(prompt)
    except Exception as pii_err:
        logger.warning("PII redaction skipped due to error: %s", pii_err)
        return prompt


def _record_success_telemetry(
    endpoint: str,
    feature: str,
    model_name: str,
    latency_ms: int,
    usage: TokenUsage,
    agent_name: Optional[str] = None,
) -> None:
    try:
        from utils.database import log_gemini_api_call

        log_gemini_api_call(
            endpoint=endpoint,
            model_name=model_name,
            prompt_tokens=usage.prompt_tokens,
            candidate_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
            latency_ms=latency_ms,
            status="success",
        )
    except Exception as log_err:
        logger.debug("Non-fatal LLM usage log error: %s", log_err)

    try:
        from utils.ai_metrics import OUTCOME_SUCCESS, record_ai_call_metric

        record_ai_call_metric(
            feature=feature,
            agent_name=agent_name or feature,
            model=model_name,
            latency_ms=latency_ms,
            token_count=usage.total_tokens,
            prompt_tokens=usage.prompt_tokens,
            candidate_tokens=usage.completion_tokens,
            success=True,
            outcome=OUTCOME_SUCCESS,
            error_type=None,
        )
    except Exception as metric_err:
        logger.debug("Non-fatal AI metrics recording error: %s", metric_err)


def _record_failure_telemetry(
    endpoint: str,
    feature: str,
    model_name: str,
    latency_ms: int,
    prompt: str,
    error_type: str,
    clean_err: str = "",
    log_db: bool = True,
    agent_name: Optional[str] = None,
) -> None:
    est_prompt_tokens = max(1, len(prompt or "") // 4)
    try:
        from utils.ai_metrics import normalize_ai_outcome, record_ai_call_metric

        norm_outcome = normalize_ai_outcome(success=False, error_type=error_type)
        record_ai_call_metric(
            feature=feature,
            agent_name=agent_name or feature,
            model=model_name,
            latency_ms=latency_ms,
            token_count=est_prompt_tokens,
            prompt_tokens=est_prompt_tokens,
            candidate_tokens=0,
            success=False,
            outcome=norm_outcome,
            error_type=error_type,
        )
    except Exception as metric_err:
        logger.debug("Non-fatal AI metrics recording error: %s", metric_err)

    if log_db:
        try:
            from utils.database import log_gemini_api_call

            log_gemini_api_call(
                endpoint=endpoint,
                model_name=model_name,
                prompt_tokens=est_prompt_tokens,
                candidate_tokens=0,
                total_tokens=est_prompt_tokens,
                latency_ms=latency_ms,
                status="failed",
                error_message=clean_err[:300],
            )
        except Exception:
            pass


def _provider_display_label(provider: LLMProvider) -> str:
    if provider.provider_name == "gemini":
        return "Gemini"
    if provider.provider_name == "openai_compatible":
        return "OpenAI-compatible"
    if provider.provider_name == "fake":
        return "Fake LLM"
    return provider.provider_name


# ==============================================================================
# Shared Retry / Timeout / Error-Mapping Execution Entry Points
# ==============================================================================

def _resolve_generation_settings(
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
) -> Tuple[float, float]:
    """Resolves explicit generation sampling settings from overrides or centralized config (#2003)."""
    if temperature is not None:
        eff_temp = max(0.0, min(2.0, float(temperature)))
    else:
        eff_temp = max(
            0.0,
            min(
                2.0,
                float(getattr(config, "AI_TEMPERATURE", getattr(config, "GEMINI_TEMPERATURE", 0.0))),
            ),
        )

    if top_p is not None:
        eff_top_p = max(0.01, min(1.0, float(top_p)))
    else:
        eff_top_p = max(
            0.01,
            min(
                1.0,
                float(getattr(config, "AI_TOP_P", getattr(config, "GEMINI_TOP_P", 0.1))),
            ),
        )
    return eff_temp, eff_top_p


def _execute_with_retry(
    *,
    system_instruction: str,
    prompt: str,
    json_mode: bool,
    endpoint_label: str,
    schema_hint: Optional[Dict[str, Any]] = None,
    model: Optional[str] = None,
    models: Optional[Any] = None,
    fallback_models: Optional[Any] = None,
    allow_fallback: bool = True,
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    max_retries: Optional[int] = None,
    max_attempts: Optional[int] = None,
    initial_delay: Optional[float] = None,
    backoff_factor: Optional[float] = None,
    max_delay: Optional[float] = None,
    jitter: Optional[bool] = None,
    request_timeout: Optional[float] = None,
    feature: Optional[str] = None,
    agent_name: Optional[str] = None,
    provider: Optional[LLMProvider] = None,
    retry_on_truncation: bool = True,
    _sleep_fn: Callable[[float], None] = time.sleep,
) -> Tuple[LLMResponse, TokenUsage, LLMProvider]:
    """
    Executes either `generate_json` or `generate_text` on the resolved `LLMProvider`
    with shared retry/backoff, ordered fallback models on exhausted retryable errors (#2076),
    timeout forwarding, PII redaction, telemetry, and error mapping.
    """
    clear_last_used_model()
    active_provider = provider or get_provider()
    display_label = _provider_display_label(active_provider)
    resolved_agent = _resolve_effective_agent(agent_name, _resolve_effective_feature(feature))

    if max_attempts is not None:
        total_attempts = max(1, min(int(max_attempts), 3))
        retries = total_attempts - 1
    elif max_retries is not None:
        retries = max(0, int(max_retries))
        total_attempts = max(1, retries + 1)
    else:
        default_retries = getattr(config, "AI_RETRY_ATTEMPTS", getattr(config, "GEMINI_RETRY_ATTEMPTS", 2))
        total_attempts = max(1, min(int(default_retries) + 1, 3))
        retries = total_attempts - 1
    init_d = (
        initial_delay
        if initial_delay is not None
        else getattr(config, "AI_RETRY_INITIAL_DELAY", getattr(config, "GEMINI_RETRY_INITIAL_DELAY", 1.0))
    )
    factor = (
        backoff_factor
        if backoff_factor is not None
        else getattr(config, "AI_RETRY_BACKOFF_FACTOR", getattr(config, "GEMINI_RETRY_BACKOFF_FACTOR", 2.0))
    )
    if max_delay is not None:
        max_d = max_delay
    elif initial_delay is not None:
        max_d = max(getattr(config, "GEMINI_RETRY_MAX_DELAY", 10.0), init_d * (factor ** retries))
    else:
        max_d = getattr(config, "GEMINI_RETRY_MAX_DELAY", 10.0)
    use_jitter = jitter if jitter is not None else getattr(config, "GEMINI_RETRY_JITTER", True)

    effective_timeout = get_gemini_request_timeout(request_timeout)
    effective_feature = _resolve_effective_feature(feature)
    effective_prompt = _apply_pii_redaction(prompt)

    total_attempts = max(1, retries + 1)
    model_candidates = get_configured_model_list(
        primary_model=model,
        models=models,
        fallback_models=fallback_models,
        allow_fallback=allow_fallback,
        provider=active_provider,
    )
    primary_model = model_candidates[0]
    effective_temp, effective_top_p = _resolve_generation_settings(temperature, top_p)

    allow_truncation_retry = bool(retry_on_truncation and max_attempts != 1)
    max_loop_attempts = total_attempts + (1 if allow_truncation_retry else 0)
    models_tried: List[str] = []

    for model_idx, effective_model in enumerate(model_candidates):
        models_tried.append(effective_model)
        if model_idx > 0:
            logger.warning(
                "Retrying %s request using fallback model '%s' (attempt 1/%d; failed models=%s).",
                display_label,
                effective_model,
                total_attempts,
                ", ".join(models_tried[:-1]),
            )

        req = LLMRequest(
            prompt=effective_prompt,
            system_instruction=system_instruction,
            temperature=effective_temp,
            top_p=effective_top_p,
            timeout=effective_timeout,
            model=effective_model,
            schema_hint=schema_hint,
            feature=effective_feature,
        )
        truncation_compacted = False

        for attempt in range(1, max_loop_attempts + 1):
            start_time = time.time()
            try:
                logger.info(
                    "Invoking %s model: %s (attempt %d/%d)",
                    display_label,
                    effective_model,
                    attempt,
                    total_attempts,
                )

                def _invoke_provider(current_req: LLMRequest = req):
                    return (
                        active_provider.generate_json(current_req)
                        if json_mode
                        else active_provider.generate_text(current_req)
                    )

                response = run_with_timeout(
                    _invoke_provider,
                    timeout_seconds=effective_timeout,
                    operation_name=f"{display_label} ({effective_model})",
                )
                latency_ms = int((time.time() - start_time) * 1000)
                raw_text = getattr(response, "text", "") or ""
                finish_reason = normalize_finish_reason(getattr(response, "finish_reason", ""))
                was_truncated = bool(getattr(response, "truncated", False)) or is_truncated_finish_reason(
                    finish_reason
                )
                logger.debug(
                    "%s call completed with finish_reason=%s truncated=%s",
                    display_label,
                    finish_reason or "UNSPECIFIED",
                    was_truncated,
                )

                if was_truncated:
                    reason_label = finish_reason or "MAX_TOKENS"
                    logger.warning(
                        "%s response hit output token limit (finish_reason=%s) on attempt %d.",
                        display_label,
                        reason_label,
                        attempt,
                    )
                    if allow_truncation_retry and not truncation_compacted:
                        truncation_compacted = True
                        req = LLMRequest(
                            prompt=_build_smaller_prompt_for_truncation_retry(req.prompt),
                            system_instruction=req.system_instruction,
                            temperature=req.temperature,
                            top_p=req.top_p,
                            timeout=req.timeout,
                            model=req.model,
                            schema_hint=req.schema_hint,
                            feature=req.feature,
                            metadata={**req.metadata, "truncation_retry": True},
                        )
                        logger.info(
                            "Retrying %s request with compacted prompt (new_chars=%d) after %s.",
                            display_label,
                            len(req.prompt),
                            reason_label,
                        )
                        continue

                    raise AIOutputTruncatedError(
                        f"{display_label} response was truncated at the output token limit (finish_reason={reason_label}).",
                        finish_reason=reason_label,
                    )

                if not raw_text or not raw_text.strip():
                    logger.warning("%s returned an empty or null text response.", display_label)
                    raise AIEmptyResponseError(
                        reason="blank text response",
                        provider_label=f"{display_label} API",
                    )

                resolved_usage = response.usage.resolved(
                    prompt_text=prompt,
                    output_text=raw_text,
                )
                used_model = response.model or effective_model
                response.model = used_model
                _last_used_model_var.set(used_model)
                _last_generation_info_var.set(
                    {
                        "model_name": used_model,
                        "primary_model": primary_model,
                        "fallback_used": model_idx > 0,
                        "models_tried": list(models_tried),
                    }
                )
                _record_success_telemetry(
                    endpoint=endpoint_label,
                    feature=effective_feature,
                    model_name=used_model,
                    latency_ms=latency_ms,
                    usage=resolved_usage,
                    agent_name=resolved_agent,
                )
                return response, resolved_usage, active_provider

            except AIResponseFormatError as fmt_err:
                latency_ms = int((time.time() - start_time) * 1000)
                logger.warning(
                    "%s response rejected (%s): %s",
                    display_label,
                    fmt_err.__class__.__name__,
                    scrub_api_key(str(fmt_err)),
                )
                _record_failure_telemetry(
                    endpoint=endpoint_label,
                    feature=effective_feature,
                    model_name=effective_model,
                    latency_ms=latency_ms,
                    prompt=prompt,
                    error_type=fmt_err.__class__.__name__,
                    log_db=False,
                    agent_name=resolved_agent,
                )
                raise

            except Exception as exc:
                classified = classify_provider_error(exc, provider_name=f"{display_label} API")
                latency_ms = int((time.time() - start_time) * 1000)
                clean_err = scrub_api_key(str(exc))

                _record_failure_telemetry(
                    endpoint=endpoint_label,
                    feature=effective_feature,
                    model_name=effective_model,
                    latency_ms=latency_ms,
                    prompt=prompt,
                    error_type=classified.__class__.__name__,
                    clean_err=clean_err,
                    log_db=True,
                    agent_name=resolved_agent,
                )

                if classified.retryable and attempt < total_attempts:
                    delay = calculate_backoff_delay(
                        attempt=attempt,
                        initial_delay=init_d,
                        backoff_factor=factor,
                        max_delay=max_d,
                        use_jitter=use_jitter,
                    )
                    logger.warning(
                        "%s API transient failure on model '%s' attempt %d/%d (%s: %s). Retrying in %.2fs...",
                        display_label,
                        effective_model,
                        attempt,
                        total_attempts,
                        classified.__class__.__name__,
                        clean_err,
                        delay,
                    )
                    _sleep_fn(delay)
                    continue

                if not classified.retryable:
                    logger.error(
                        "%s API permanent failure encountered on model '%s' attempt %d (%s: %s). Failing fast.",
                        display_label,
                        effective_model,
                        attempt,
                        classified.__class__.__name__,
                        clean_err,
                    )
                    raise classified from exc

                has_fallback = (model_idx + 1) < len(model_candidates)
                if has_fallback:
                    next_model = model_candidates[model_idx + 1]
                    logger.warning(
                        "%s API transient retries exhausted on model '%s' after %d attempts (%s: %s). "
                        "Falling back to '%s'.",
                        display_label,
                        effective_model,
                        total_attempts,
                        classified.__class__.__name__,
                        clean_err,
                        next_model,
                    )
                    break

                logger.error(
                    "%s API request failed after %d attempts across model(s) [%s]. "
                    "All transient retries exhausted. Error: %s",
                    display_label,
                    total_attempts,
                    ", ".join(models_tried),
                    clean_err,
                )
                if isinstance(classified, AITimeoutError):
                    classified.user_friendly_message = (
                        f"The AI request timed out after {effective_timeout:g}s and the AI service is busy. "
                        "Please try again in a moment."
                    )
                else:
                    classified.user_friendly_message = "The AI service is busy, please try again in a minute."
                raise classified from exc

    raise AIAnalysisError("Exhausted AI execution attempts unexpectedly.", retryable=False)


def generate_text(
    system_instruction: str,
    prompt: str,
    *,
    model: Optional[str] = None,
    models: Optional[Any] = None,
    fallback_models: Optional[Any] = None,
    allow_fallback: bool = True,
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    max_retries: Optional[int] = None,
    max_attempts: Optional[int] = None,
    initial_delay: Optional[float] = None,
    backoff_factor: Optional[float] = None,
    max_delay: Optional[float] = None,
    jitter: Optional[bool] = None,
    request_timeout: Optional[float] = None,
    feature: Optional[str] = None,
    agent_name: Optional[str] = None,
    provider: Optional[LLMProvider] = None,
    retry_on_truncation: bool = True,
    _sleep_fn: Callable[[float], None] = time.sleep,
) -> LLMResponse:
    """
    Generates plain text (plus normalized `TokenUsage`) via the active `LLMProvider`
    with shared retry, model fallback, timeout, PII redaction, and telemetry handling.
    """
    response, resolved_usage, _ = _execute_with_retry(
        system_instruction=system_instruction,
        prompt=prompt,
        json_mode=False,
        endpoint_label="generate_text",
        model=model,
        models=models,
        fallback_models=fallback_models,
        allow_fallback=allow_fallback,
        temperature=temperature,
        top_p=top_p,
        max_retries=max_retries,
        max_attempts=max_attempts,
        initial_delay=initial_delay,
        backoff_factor=backoff_factor,
        max_delay=max_delay,
        jitter=jitter,
        request_timeout=request_timeout,
        feature=feature,
        agent_name=agent_name,
        provider=provider,
        retry_on_truncation=retry_on_truncation,
        _sleep_fn=_sleep_fn,
    )
    try:
        from utils.prompt_security import redact_sensitive_information

        clean_text = redact_sensitive_information(response.text)
    except Exception:
        clean_text = response.text

    return LLMResponse(
        text=clean_text,
        usage=resolved_usage,
        model=response.model,
        provider=response.provider,
        raw_response=response.raw_response,
    )


def generate_json(
    system_instruction: str,
    prompt: str,
    *,
    schema_hint: Optional[Dict[str, Any]] = None,
    model: Optional[str] = None,
    models: Optional[Any] = None,
    fallback_models: Optional[Any] = None,
    allow_fallback: bool = True,
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    max_retries: Optional[int] = None,
    max_attempts: Optional[int] = None,
    initial_delay: Optional[float] = None,
    backoff_factor: Optional[float] = None,
    max_delay: Optional[float] = None,
    jitter: Optional[bool] = None,
    request_timeout: Optional[float] = None,
    feature: Optional[str] = None,
    agent_name: Optional[str] = None,
    provider: Optional[LLMProvider] = None,
    retry_on_truncation: bool = True,
    _sleep_fn: Callable[[float], None] = time.sleep,
) -> Union[Dict[str, Any], List[Any]]:
    """
    Generates structured JSON via the active `LLMProvider`, extracting/repairing JSON,
    enforcing dict/list output, and mapping errors consistently.
    """
    response, _, active_provider = _execute_with_retry(
        system_instruction=system_instruction,
        prompt=prompt,
        json_mode=True,
        endpoint_label="generate_json_response",
        schema_hint=schema_hint,
        model=model,
        models=models,
        fallback_models=fallback_models,
        allow_fallback=allow_fallback,
        temperature=temperature,
        top_p=top_p,
        max_retries=max_retries,
        max_attempts=max_attempts,
        initial_delay=initial_delay,
        backoff_factor=backoff_factor,
        max_delay=max_delay,
        jitter=jitter,
        request_timeout=request_timeout,
        feature=feature,
        agent_name=agent_name,
        provider=provider,
        retry_on_truncation=retry_on_truncation,
        _sleep_fn=_sleep_fn,
    )

    display_label = _provider_display_label(active_provider)
    finish_reason = normalize_finish_reason(getattr(response, "finish_reason", ""))
    if bool(getattr(response, "truncated", False)) or is_truncated_finish_reason(finish_reason):
        raise AIOutputTruncatedError(
            f"{display_label} output was truncated (finish_reason={finish_reason or 'MAX_TOKENS'}); refusing partial JSON.",
            finish_reason=finish_reason or "MAX_TOKENS",
        )

    raw_text = response.text

    try:
        cleaned_json = extract_json_string(raw_text)
        parsed_data = json.loads(cleaned_json)
    except json.JSONDecodeError as jde:
        logger.error(
            "JSON decoding failed. Content was: %s... Error: %s",
            raw_text[:500] if raw_text else "None",
            jde,
        )
        try:
            from utils.gemini_response_validator import attempt_json_repair

            repaired = attempt_json_repair(raw_text)
            if repaired is not None and isinstance(repaired, (dict, list)):
                logger.info("Successfully recovered truncated/malformed JSON response (#277).")
                return repaired
        except Exception as repair_err:
            logger.debug("JSON repair attempt failed: %s", repair_err)

        raise AIResponseFormatError(
            f"Failed to parse {display_label} response as valid JSON: {jde}"
        ) from jde

    if not isinstance(parsed_data, (dict, list)):
        raise AIResponseFormatError("Parsed AI output is neither a dictionary nor a list.")

    try:
        from utils.prompt_security import redact_sensitive_information

        parsed_data = redact_sensitive_information(parsed_data)
    except Exception:
        pass

    return parsed_data


def extract_completed_sections_from_buffer(
    buffer: str,
    completed: Set[str],
    expected_sections: Optional[List[str]] = None,
) -> List[Tuple[str, Any]]:
    """
    Scans a streaming JSON buffer and extracts fully completed top-level sections
    without waiting for the entire document to close (#764).
    """
    sections = expected_sections or STANDARD_ANALYSIS_SECTIONS
    results: List[Tuple[str, Any]] = []

    for sec in sections:
        if sec in completed:
            continue

        pattern = re.compile(rf'"{re.escape(sec)}"\s*:\s*')
        m = pattern.search(buffer)
        if not m:
            continue

        start_idx = m.end()
        while start_idx < len(buffer) and buffer[start_idx] in " \t\r\n":
            start_idx += 1

        if start_idx >= len(buffer):
            continue

        open_char = buffer[start_idx]
        if open_char == "{":
            close_char = "}"
        elif open_char == "[":
            close_char = "]"
        elif open_char == '"':
            close_char = '"'
        else:
            continue

        in_string = open_char == '"'
        escape = False
        depth = 1
        end_idx = None

        for i in range(start_idx + 1, len(buffer)):
            c = buffer[i]
            if escape:
                escape = False
                continue
            if c == "\\":
                escape = True
                continue
            if c == '"':
                in_string = not in_string
                if open_char == '"' and not in_string:
                    end_idx = i + 1
                    break
                continue
            if not in_string:
                if c == open_char:
                    depth += 1
                elif c == close_char:
                    depth -= 1
                    if depth == 0:
                        end_idx = i + 1
                        break

        if end_idx is not None:
            snippet = buffer[start_idx:end_idx]
            try:
                val = json.loads(snippet)
                if isinstance(val, (dict, list, str)):
                    try:
                        from utils.prompt_security import redact_sensitive_information

                        val = redact_sensitive_information(val)
                    except Exception:
                        pass
                results.append((sec, val))
                completed.add(sec)
            except Exception:
                pass

    return results


def stream_json_sections(
    system_instruction: str,
    prompt: str,
    expected_sections: Optional[List[str]] = None,
    is_cancelled_fn: Optional[Callable[[], bool]] = None,
    request_timeout: Optional[float] = None,
    feature: Optional[str] = "analysis",
    schema_hint: Optional[Dict[str, Any]] = None,
    provider: Optional[LLMProvider] = None,
    model: Optional[str] = None,
    models: Optional[Any] = None,
    fallback_models: Optional[Any] = None,
    allow_fallback: bool = True,
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
) -> Generator[Tuple[str, Any], None, None]:
    """
    Streams structured JSON sections from the active `LLMProvider` (#764, #983, #2076).
    Falls back seamlessly to secondary configured models if a retryable error occurs before output begins.
    """
    from utils.llm.errors import format_ai_error_for_user

    clear_last_used_model()
    active_provider = provider or get_provider()
    display_label = _provider_display_label(active_provider)
    effective_timeout = get_gemini_request_timeout(request_timeout)
    sections_list = expected_sections or STANDARD_ANALYSIS_SECTIONS
    effective_prompt = _apply_pii_redaction(prompt)
    model_candidates = get_configured_model_list(
        primary_model=model,
        models=models,
        fallback_models=fallback_models,
        allow_fallback=allow_fallback,
        provider=active_provider,
    )
    primary_model = model_candidates[0]
    models_tried: List[str] = []

    completed_sections: Set[str] = set()
    buffer = ""
    _stream_end = object()
    effective_temp, effective_top_p = _resolve_generation_settings(temperature, top_p)

    for model_idx, stream_model in enumerate(model_candidates):
        models_tried.append(stream_model)
        completed_sections = set()
        buffer = ""
        stream_start = time.monotonic()

        logger.info(
            "Initiating streaming %s response for feature=%s model=%s",
            display_label,
            feature,
            stream_model,
        )

        try:
            req = LLMRequest(
                prompt=effective_prompt,
                system_instruction=system_instruction,
                temperature=effective_temp,
                top_p=effective_top_p,
                timeout=effective_timeout,
                model=stream_model,
                schema_hint=schema_hint,
                feature=feature or "analysis",
            )
            stream_iter = iter(active_provider.stream_text(req))
            while True:
                remaining = effective_timeout - (time.monotonic() - stream_start)
                if remaining <= 0:
                    logger.warning(
                        "%s streaming request timed out after %.2fs.",
                        display_label,
                        effective_timeout,
                    )
                    raise AITimeoutError(
                        f"{display_label} stream timed out after {effective_timeout:.2f}s",
                        user_friendly_message=(
                            f"The AI request timed out after {effective_timeout:g}s and the AI service is busy. "
                            "Please try again in a moment."
                        ),
                    )
                chunk_text = run_with_timeout(
                    lambda: next(stream_iter, _stream_end),
                    timeout_seconds=remaining,
                    operation_name=f"{display_label} stream ({stream_model})",
                )
                if chunk_text is _stream_end:
                    break

                if is_cancelled_fn and is_cancelled_fn():
                    logger.info("Cancellation detected during %s stream iteration. Halting stream.", display_label)
                    yield ("_cancelled", {"completed_sections": list(completed_sections)})
                    return

                if not chunk_text:
                    continue

                buffer += chunk_text
                for sec_name, sec_data in extract_completed_sections_from_buffer(
                    buffer=buffer,
                    completed=completed_sections,
                    expected_sections=sections_list,
                ):
                    logger.info("Streamed section complete: '%s'", sec_name)
                    yield (sec_name, sec_data)

            for sec_name, sec_data in extract_completed_sections_from_buffer(
                buffer=buffer,
                completed=completed_sections,
                expected_sections=sections_list,
            ):
                logger.info("Streamed final section complete: '%s'", sec_name)
                yield (sec_name, sec_data)

            if not buffer.strip():
                logger.warning("%s streaming response was empty (no content chunks received).", display_label)
                raise AIEmptyResponseError(
                    reason="empty stream response",
                    provider_label=f"{display_label} API",
                )

            _last_used_model_var.set(stream_model)
            _last_generation_info_var.set(
                {
                    "model_name": stream_model,
                    "primary_model": primary_model,
                    "fallback_used": model_idx > 0,
                    "models_tried": list(models_tried),
                }
            )
            return

        except Exception as stream_err:
            classified = classify_provider_error(stream_err, provider_name=f"{display_label} API")
            clean_err = scrub_api_key(str(stream_err))
            can_fallback = (
                classified.retryable
                and not buffer.strip()
                and not completed_sections
                and (model_idx + 1) < len(model_candidates)
            )
            if can_fallback:
                logger.warning(
                    "Streaming failed on model '%s' before output (%s). Falling back to '%s'.",
                    stream_model,
                    clean_err,
                    model_candidates[model_idx + 1],
                )
                continue

            logger.warning(
                "Error occurred during %s response streaming: %s. Completed sections: %s",
                display_label,
                clean_err,
                list(completed_sections),
            )
            yield (
                "_stream_error",
                {
                    "error": format_ai_error_for_user(classified),
                    "error_details": clean_err,
                    "completed_sections": list(completed_sections),
                },
            )
            return
