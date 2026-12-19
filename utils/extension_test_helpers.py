"""Focused helper utilities for testing browser-extension message payloads."""

from __future__ import annotations

from typing import Any, Dict


def normalize_extension_message(message: Dict[str, Any] | None) -> Dict[str, Any]:
    """Validate and normalize a message payload received from the browser extension."""
    if not isinstance(message, dict):
        return {"ok": False, "error": "Invalid message payload."}
    action = str(message.get("action") or "").strip()
    text = str(message.get("text") or "").strip()
    if not action:
        return {"ok": False, "error": "Missing action field."}
    return {"ok": True, "action": action, "text": text, "length": len(text)}
