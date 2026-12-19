"""Browser-extension job-description payload guard and scripting error handler."""

from __future__ import annotations

from typing import Any, Dict, Optional


MAX_EXTENSION_JD_CHARS = 8000


def prepare_extension_jd_payload(
    raw_text: Optional[str],
    scripting_error: Optional[str] = None,
    max_chars: int = MAX_EXTENSION_JD_CHARS,
) -> Dict[str, Any]:
    """Handle scripting errors and long JD truncation safely for the extension."""
    if scripting_error:
        return {
            "ok": False,
            "error": f"Could not read page content: {scripting_error}",
            "text": "",
            "was_truncated": False,
        }
    text = (raw_text or "").strip()
    was_truncated = len(text) > max_chars
    return {
        "ok": True,
        "error": "",
        "text": text[:max_chars],
        "was_truncated": was_truncated,
    }
