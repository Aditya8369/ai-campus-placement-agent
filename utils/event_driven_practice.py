"""Event-driven systems interview exercise helpers."""

from __future__ import annotations

from typing import Dict, List

SCENARIOS: List[Dict[str, str]] = [
    {"id": "dlq", "prompt": "How do you handle poison messages that fail repeatedly?", "key_concept": "Dead-letter queue (DLQ)"},
    {"id": "ordering", "prompt": "How do you preserve per-user event ordering at scale?", "key_concept": "Partitioning by user_id"},
]


def get_event_driven_scenarios() -> List[Dict[str, str]]:
    return list(SCENARIOS)
