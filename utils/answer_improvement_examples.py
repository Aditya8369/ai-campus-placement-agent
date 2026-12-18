"""Before/after answer improvement examples for interview practice."""

from __future__ import annotations

from typing import Dict


def build_answer_improvement_example(topic: str = "general") -> Dict[str, str]:
    """Return a concise weak-vs-strong example for the given interview topic."""
    return {
        "topic": topic,
        "weak_example": "I worked on a backend project and it was fast.",
        "strong_example": (
            "I built a Flask REST API with PostgreSQL indexing, reducing p95 "
            "response latency from 420ms to 95ms across 10k daily requests."
        ),
        "why_it_works": "Adds concrete technologies, measurable impact, and scale.",
    }
