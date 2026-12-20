"""System-design diagram practice prompt helpers."""

from __future__ import annotations

from typing import Dict, List

PROMPTS: Dict[str, List[str]] = {
    "url_shortener": ["API Gateway", "Short-code Generator", "Key-Value Store", "Cache", "Analytics Queue"],
    "chat_app": ["WebSocket Gateway", "Presence Service", "Message Store", "Push Notification Service"],
}


def get_design_components(prompt_key: str) -> List[str]:
    key = (prompt_key or "").strip().lower()
    if key not in PROMPTS:
        raise ValueError(f"Unknown prompt key: {prompt_key}")
    return list(PROMPTS[key])
