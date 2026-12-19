"""Structured live-coding practice checklist."""

from __future__ import annotations

from typing import Dict, Iterable, List

LIVE_CODING_STEPS: List[str] = [
    "Clarify constraints and edge cases",
    "State brute-force approach and complexity",
    "Design optimal approach before coding",
    "Write clean, modular code",
    "Dry-run with sample and edge test cases",
]


def score_live_coding_checklist(completed: Iterable[str]) -> Dict[str, object]:
    done = {s.strip() for s in completed if s and s.strip()}
    missing = [s for s in LIVE_CODING_STEPS if s not in done]
    return {"completed": len(LIVE_CODING_STEPS) - len(missing), "total": len(LIVE_CODING_STEPS), "missing": missing}
