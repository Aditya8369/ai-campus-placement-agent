"""Expanded job role catalog and custom role validation helpers."""

from __future__ import annotations

from typing import List


BUILTIN_JOB_ROLES: List[str] = [
    "Software Development Engineer",
    "Backend Engineer",
    "Frontend Engineer",
    "Full Stack Engineer",
    "Data Analyst",
    "Data Scientist",
    "Machine Learning Engineer",
    "DevOps / SRE Engineer",
    "Cloud Engineer",
    "Cybersecurity Analyst",
    "QA / SDET Engineer",
    "Product Manager",
    "UI/UX Designer",
]


def resolve_target_role(selected_role: str, custom_role: str = "") -> str:
    """Return a validated custom role if provided, otherwise the selected built-in role."""
    custom = " ".join((custom_role or "").split())
    if custom:
        if len(custom) < 2 or len(custom) > 80:
            raise ValueError("Custom role must be between 2 and 80 characters.")
        return custom
    selected = " ".join((selected_role or "").split())
    if not selected:
        raise ValueError("Please select a job role or enter a custom role.")
    return selected
