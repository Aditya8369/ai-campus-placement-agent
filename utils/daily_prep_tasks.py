"""Daily preparation task checklist and completion tracking helpers."""

from __future__ import annotations

from typing import Any, Dict, List


def generate_daily_prep_tasks(focus_area: str = "DSA & Resume") -> List[Dict[str, Any]]:
    """Return a concise list of daily preparation tasks."""
    return [
        {"id": "task-1", "title": f"Complete 2 practice items in {focus_area}", "completed": False},
        {"id": "task-2", "title": "Review 1 saved interview question", "completed": False},
        {"id": "task-3", "title": "Check upcoming application deadlines", "completed": False},
    ]


def toggle_daily_task(tasks: List[Dict[str, Any]], task_id: str) -> List[Dict[str, Any]]:
    """Toggle completion status for a specific daily task."""
    updated = []
    for t in tasks or []:
        copy_t = dict(t)
        if str(copy_t.get("id")) == str(task_id):
            copy_t["completed"] = not bool(copy_t.get("completed"))
        updated.append(copy_t)
    return updated
