"""Curated engineering reading list for placement preparation."""

from __future__ import annotations

from typing import Dict, List

READING_LIST: List[Dict[str, str]] = [
    {"title": "Designing Data-Intensive Applications", "author": "Martin Kleppmann", "topic": "systems"},
    {"title": "Clean Code", "author": "Robert C. Martin", "topic": "software-engineering"},
    {"title": "Introduction to Algorithms", "author": "Cormen et al.", "topic": "algorithms"},
    {"title": "Database Internals", "author": "Alex Petrov", "topic": "databases"},
]


def get_reading_list(topic: str = "") -> List[Dict[str, str]]:
    t = (topic or "").strip().lower()
    if not t:
        return list(READING_LIST)
    return [item for item in READING_LIST if item["topic"] == t]
