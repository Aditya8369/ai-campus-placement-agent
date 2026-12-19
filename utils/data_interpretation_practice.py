"""Visual data interpretation practice set helpers."""

from __future__ import annotations

from typing import Dict, List

QUESTIONS: List[Dict[str, object]] = [
    {
        "id": "di-growth",
        "prompt": "Placement offers grew from 200 in 2024 to 250 in 2025. What is the percentage growth?",
        "data": {"2024": 200, "2025": 250},
        "answer": 25.0,
    },
    {
        "id": "di-ratio",
        "prompt": "Out of 120 students, 90 were placed. What percentage were placed?",
        "data": {"total": 120, "placed": 90},
        "answer": 75.0,
    },
]


def get_di_questions() -> List[Dict[str, object]]:
    return list(QUESTIONS)


def check_di_answer(question_id: str, value: float, *, tolerance: float = 0.1) -> bool:
    for q in QUESTIONS:
        if q["id"] == question_id:
            return abs(float(value) - float(q["answer"])) <= tolerance
    raise ValueError(f"Unknown question id: {question_id}")
