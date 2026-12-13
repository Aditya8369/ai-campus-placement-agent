"""
API Request & Response Size Limits (utils/api_size_limits.py)
==============================================================
Enforces configurable byte-size limits for incoming API requests and outgoing
responses, returning clear HTTP 413 / guidance messages before spending
compute on oversized payloads (#1269).
"""

import os
from typing import Any, Dict

DEFAULT_MAX_REQUEST_BYTES = int(os.environ.get("MAX_API_REQUEST_BYTES", str(1 * 1024 * 1024)))
DEFAULT_MAX_RESPONSE_BYTES = int(os.environ.get("MAX_API_RESPONSE_BYTES", str(2 * 1024 * 1024)))


def check_request_size(
    content_length_bytes: int,
    max_bytes: int = DEFAULT_MAX_REQUEST_BYTES,
) -> Dict[str, Any]:
    if content_length_bytes > max_bytes:
        return {
            "allowed": False,
            "status_code": 413,
            "content_length": content_length_bytes,
            "max_bytes": max_bytes,
            "error": (
                f"Request payload ({content_length_bytes} bytes) exceeds the {max_bytes}-byte limit. "
                "Please reduce the payload size, paginate your request, or upload a smaller file."
            ),
        }
    return {
        "allowed": True,
        "status_code": 200,
        "content_length": content_length_bytes,
        "max_bytes": max_bytes,
    }


def check_response_size(
    payload_bytes: bytes,
    max_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
) -> Dict[str, Any]:
    size = len(payload_bytes)
    if size > max_bytes:
        return {
            "allowed": False,
            "status_code": 500,
            "response_bytes": size,
            "max_bytes": max_bytes,
            "error": (
                f"Response payload ({size} bytes) exceeds the {max_bytes}-byte limit. "
                "Use pagination or request fewer fields."
            ),
        }
    return {
        "allowed": True,
        "status_code": 200,
        "response_bytes": size,
        "max_bytes": max_bytes,
    }
