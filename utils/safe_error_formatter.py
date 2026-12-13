"""
Safe User-Facing Error Formatter (utils/safe_error_formatter.py)
================================================================
Converts internal exceptions into generic, user-friendly error payloads
with a correlation reference ID while keeping stack traces, file paths,
SQL queries, and API keys out of HTTP responses (#1581).
"""

import logging
import uuid
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

SAFE_ERROR_MESSAGES: Dict[str, str] = {
    "database": "A temporary database error occurred. Please try again in a moment.",
    "ai_provider": "The AI analysis service is temporarily unavailable. Please try again shortly.",
    "file_parse": "We could not read the uploaded file. Please check that it is a valid PDF or DOCX.",
    "validation": "Some submitted fields are invalid. Please review your input and try again.",
    "unexpected": "An unexpected error occurred. Please try again or contact support with your reference ID.",
}


def format_safe_error_response(
    exc: Exception,
    category: str = "unexpected",
    status_code: int = 500,
    reference_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Logs the internal exception with `reference_id` and returns a sanitized
    user-facing error dictionary.
    """
    ref_id = reference_id or f"err_{uuid.uuid4().hex[:10]}"
    logger.error("Internal error [%s] (%s): %s", ref_id, category, exc, exc_info=True)

    user_message = SAFE_ERROR_MESSAGES.get(category, SAFE_ERROR_MESSAGES["unexpected"])
    return {
        "success": False,
        "status_code": status_code,
        "reference_id": ref_id,
        "error": user_message,
    }
