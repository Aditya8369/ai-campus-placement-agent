"""Database normalization practice exercises for interview preparation."""

from __future__ import annotations

from typing import Dict, List

EXERCISES: List[Dict[str, str]] = [
    {
        "id": "1nf-repeating-groups",
        "schema": "Student(id, name, phone_numbers_csv)",
        "violation": "1NF",
        "explanation": "Multi-valued comma-separated phone numbers violate atomicity in 1NF.",
    },
    {
        "id": "2nf-partial-dependency",
        "schema": "Enrollment(student_id, course_id, course_title)",
        "violation": "2NF",
        "explanation": "course_title depends only on course_id, a proper subset of the composite key.",
    },
    {
        "id": "3nf-transitive-dependency",
        "schema": "Employee(emp_id, dept_id, dept_location)",
        "violation": "3NF",
        "explanation": "dept_location depends transitively on emp_id through dept_id.",
    },
]


def get_normalization_exercises() -> List[Dict[str, str]]:
    return list(EXERCISES)


def check_normalization_answer(exercise_id: str, guess: str) -> Dict[str, object]:
    for ex in EXERCISES:
        if ex["id"] == exercise_id:
            correct = (guess or "").strip().upper() == ex["violation"]
            return {"correct": correct, "expected": ex["violation"], "explanation": ex["explanation"]}
    raise ValueError(f"Unknown exercise id: {exercise_id}")
