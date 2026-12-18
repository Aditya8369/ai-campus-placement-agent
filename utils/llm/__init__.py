"""
Provider-agnostic LLM abstraction package (#983).

Exports the provider interface (`LLMProvider`, `LLMRequest`, `LLMResponse`, `TokenUsage`),
canonical application error types (`AIAnalysisError` subclasses), provider implementations
(`GeminiProvider`, `OpenAICompatibleProvider`, `FakeLLMProvider`), and shared execution/
selection utilities (`get_provider`, `generate_text`, `generate_json`, `stream_json_sections`).
"""

from utils.llm.base import LLMProvider, LLMRequest, LLMResponse, TokenUsage
from utils.llm.errors import (
    AIAnalysisError,
    AIAuthError,
    AIBadRequestError,
    AIBlockedResponseError,
    AIEmptyResponseError,
    AINetworkError,
    AIRateLimitError,
    AIResponseFormatError,
    AIServiceUnavailableError,
    AITimeoutError,
    classify_gemini_error,
    classify_provider_error,
    format_ai_error_for_user,
    is_transient_error,
    scrub_api_key,
)
from utils.llm.fake_provider import FakeLLMProvider
from utils.llm.gemini_provider import (
    GeminiProvider,
    build_gemini_client,
    extract_gemini_response_text,
    inspect_gemini_response,
)
from utils.llm.openai_provider import OpenAICompatibleProvider
from utils.llm.service import (
    STANDARD_ANALYSIS_SECTIONS,
    calculate_backoff_delay,
    clear_last_used_model,
    extract_completed_sections_from_buffer,
    extract_json_string,
    generate_json,
    generate_text,
    get_configured_model_list,
    get_configured_provider_name,
    get_last_generation_info,
    get_last_used_model,
    get_provider,
    get_registered_providers,
    is_ai_configured,
    parse_model_list,
    register_provider,
    set_active_provider,
    stream_json_sections,
    use_provider,
)

__all__ = [
    "AIAnalysisError",
    "AIAuthError",
    "AIBadRequestError",
    "AIBlockedResponseError",
    "AIEmptyResponseError",
    "AINetworkError",
    "AIRateLimitError",
    "AIResponseFormatError",
    "AIServiceUnavailableError",
    "AITimeoutError",
    "FakeLLMProvider",
    "GeminiProvider",
    "LLMProvider",
    "LLMRequest",
    "LLMResponse",
    "OpenAICompatibleProvider",
    "STANDARD_ANALYSIS_SECTIONS",
    "TokenUsage",
    "build_gemini_client",
    "calculate_backoff_delay",
    "classify_gemini_error",
    "classify_provider_error",
    "clear_last_used_model",
    "extract_completed_sections_from_buffer",
    "extract_json_string",
    "format_ai_error_for_user",
    "generate_json",
    "generate_text",
    "get_configured_model_list",
    "get_configured_provider_name",
    "get_last_generation_info",
    "get_last_used_model",
    "get_provider",
    "get_registered_providers",
    "is_ai_configured",
    "is_transient_error",
    "parse_model_list",
    "register_provider",
    "scrub_api_key",
    "set_active_provider",
    "stream_json_sections",
    "use_provider",
]
