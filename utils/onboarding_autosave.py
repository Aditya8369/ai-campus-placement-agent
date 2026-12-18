"""Automatic onboarding progress persistence helpers."""

from __future__ import annotations

from typing import Any, Dict, List


class OnboardingProgressStore:
    """Stores and resumes per-user onboarding step completion automatically."""

    def __init__(self) -> None:
        self._store: Dict[str, Dict[str, Any]] = {}

    def save_step(self, user_id: str, step_key: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Auto-save a completed onboarding step for `user_id`."""
        uid = str(user_id)
        record = self._store.setdefault(uid, {"completed_steps": [], "step_data": {}})
        if step_key not in record["completed_steps"]:
            record["completed_steps"].append(step_key)
        record["step_data"][step_key] = dict(data or {})
        return dict(record)

    def get_progress(self, user_id: str) -> Dict[str, Any]:
        """Retrieve saved onboarding progress for `user_id`."""
        return dict(self._store.get(str(user_id), {"completed_steps": [], "step_data": {}}))
