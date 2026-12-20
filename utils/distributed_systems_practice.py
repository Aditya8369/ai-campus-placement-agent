"""Distributed-systems concept practice exercises."""

from __future__ import annotations

from typing import Dict, List

CONCEPTS: List[Dict[str, str]] = [
    {"id": "cap", "topic": "CAP Theorem", "summary": "Under a network partition, a distributed store trades off consistency vs availability."},
    {"id": "quorum", "topic": "Quorum Reads/Writes", "summary": "Strong overlap holds when R + W > N."},
    {"id": "idempotency", "topic": "Idempotency", "summary": "Repeated identical requests produce the same state as a single request."},
]


def get_distributed_concepts() -> List[Dict[str, str]]:
    return list(CONCEPTS)


def check_quorum_overlap(n: int, r: int, w: int) -> bool:
    return n > 0 and r > 0 and w > 0 and (r + w) > n
