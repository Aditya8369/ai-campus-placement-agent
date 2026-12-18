"""
Abstract LLM Provider Interface & Data Contracts (#983).

Defines the minimal, provider-agnostic contract (`LLMProvider`) implemented by all
AI backends (Gemini, OpenAI-compatible HTTP endpoints, and the offline Fake provider).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, Optional


@dataclass
class TokenUsage:
    """Normalized token accounting returned by LLM providers."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def resolved(self, prompt_text: str = "", output_text: str = "") -> "TokenUsage":
        """Fills missing counts with deterministic character-based estimates (~4 chars/token)."""
        p = int(self.prompt_tokens or 0)
        c = int(self.completion_tokens or 0)
        t = int(self.total_tokens or 0)
        if p <= 0 and prompt_text:
            p = max(1, len(prompt_text) // 4)
        if c <= 0 and output_text:
            c = max(1, len(output_text) // 4)
        if t <= 0:
            t = p + c
        return TokenUsage(prompt_tokens=p, completion_tokens=c, total_tokens=t)


@dataclass
class LLMRequest:
    """Normalized single-turn generation request passed to an LLMProvider."""

    prompt: str
    system_instruction: str = ""
    temperature: float = 0.0
    top_p: float = 0.1
    timeout: Optional[float] = None
    model: Optional[str] = None
    schema_hint: Optional[Dict[str, Any]] = None
    feature: str = "analysis"
    metadata: Dict[str, Any] = field(default_factory=dict)


TRUNCATED_FINISH_REASONS = frozenset(
    {
        "MAX_TOKENS",
        "LENGTH",
        "FINISH_REASON_MAX_TOKENS",
        "MODEL_LENGTH",
    }
)


def normalize_finish_reason(raw_reason: Any) -> str:
    """Normalize provider/SDK enum or string finish reasons to uppercase token names."""
    if raw_reason is None:
        return ""
    name = getattr(raw_reason, "name", None)
    value = str(name if name is not None else raw_reason).strip().upper()
    if "." in value:
        value = value.rsplit(".", 1)[-1]
    return value


def is_truncated_finish_reason(raw_reason: Any) -> bool:
    """Return True when the model stopped because it reached the output token limit."""
    return normalize_finish_reason(raw_reason) in TRUNCATED_FINISH_REASONS


@dataclass
class LLMResponse:
    """Normalized response returned by an LLMProvider."""

    text: str
    usage: TokenUsage = field(default_factory=TokenUsage)
    model: str = ""
    provider: str = ""
    raw_response: Any = None
    finish_reason: str = ""
    truncated: bool = False


class LLMProvider(ABC):
    """
    Small provider interface decoupling application logic from vendor SDKs.

    Implementations handle only provider-specific transport and formatting:
    - `generate_text(request)` -> plain text generation
    - `generate_json(request)` -> JSON-mode generation respecting optional `schema_hint`
    - `stream_text(request)` -> optional incremental text chunks (default wraps generate_json/text)
    - `is_configured()` / `health_check()` -> configuration and readiness diagnostics

    Retries, exponential backoff, PII redaction, telemetry recording, and application
    error mapping live in the shared execution layer (`utils.llm.service`).
    """

    provider_name: str = "base"

    @property
    @abstractmethod
    def default_model(self) -> str:
        """Default model identifier used by this provider."""

    @abstractmethod
    def generate_text(self, request: LLMRequest) -> LLMResponse:
        """Generate a plain-text completion for the given request."""

    @abstractmethod
    def generate_json(self, request: LLMRequest) -> LLMResponse:
        """
        Generate a JSON-formatted completion for the given request.
        Providers may use `request.schema_hint` (JSON Schema / field hints) natively
        or embed it into formatting instructions when supported.
        """

    def stream_text(self, request: LLMRequest) -> Iterator[str]:
        """
        Yield incremental text chunks for streaming callers.
        Providers without native streaming can rely on this default fallback which
        emits the complete JSON response in a single chunk.
        """
        resp = self.generate_json(request)
        if resp.text:
            yield resp.text

    def is_configured(self) -> bool:
        """Return True if credentials/settings allow invoking this provider."""
        return True

    def health_check(self, timeout: Optional[float] = None) -> Dict[str, Any]:
        """Return structured readiness metadata without exposing secrets."""
        configured = self.is_configured()
        return {
            "provider": self.provider_name,
            "model": self.default_model,
            "configured": configured,
            "status": "operational" if configured else "degraded",
        }
