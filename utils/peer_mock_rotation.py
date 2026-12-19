"""Round-robin peer mock-interview rotation schedule generator."""

from __future__ import annotations

from typing import List, Tuple


def generate_rotation_schedule(participants: List[str], rounds: int = 1) -> List[List[Tuple[str, str]]]:
    """Generate round-robin pairs; inserts BYE when participant count is odd."""
    names = [p.strip() for p in participants if p and p.strip()]
    if len(names) < 2:
        return []
    if len(names) % 2 == 1:
        names.append("BYE")
    n = len(names)
    schedule: List[List[Tuple[str, str]]] = []
    for _ in range(max(1, rounds)):
        pairs = [(names[i], names[n - 1 - i]) for i in range(n // 2)]
        schedule.append(pairs)
        names = [names[0], names[-1], *names[1:-1]]
    return schedule
