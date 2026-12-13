"""
Non-Drag Application Stage Movement (utils/application_stage_mover.py)
======================================================================
Provides keyboard- and screen-reader-accessible stage movement controls
(explicit target stage selection, move-next, move-previous, and stage history
logging) so students never have to rely on drag-and-drop alone (#1606).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

DEFAULT_STAGE_ORDER: List[str] = [
    "Saved",
    "Applied",
    "Online Assessment",
    "Interview",
    "Offer",
    "Rejected",
]


class ApplicationStageMover:
    """Manages accessible non-drag stage transitions for student applications."""

    def __init__(self, stages: Optional[List[str]] = None) -> None:
        self.stages = list(stages) if stages else list(DEFAULT_STAGE_ORDER)
        self._applications: Dict[str, Dict[str, Any]] = {}

    def register_application(self, app_id: str, company: str, role: str, stage: str = "Saved") -> Dict[str, Any]:
        if stage not in self.stages:
            raise ValueError(f"Unknown stage '{stage}'. Valid stages: {self.stages}")
        record = {
            "id": app_id,
            "company": company,
            "role": role,
            "stage": stage,
            "history": [
                {
                    "from_stage": None,
                    "to_stage": stage,
                    "method": "initial",
                    "changed_at": datetime.now(timezone.utc).isoformat(),
                }
            ],
        }
        self._applications[app_id] = record
        return dict(record)

    def move_to_stage(self, app_id: str, target_stage: str, method: str = "dropdown") -> Dict[str, Any]:
        if app_id not in self._applications:
            return {"success": False, "error": f"Application '{app_id}' not found."}
        if target_stage not in self.stages:
            return {
                "success": False,
                "error": f"Invalid target stage '{target_stage}'.",
                "available_stages": list(self.stages),
            }

        app = self._applications[app_id]
        previous = app["stage"]
        if previous == target_stage:
            return {
                "success": True,
                "changed": False,
                "application": dict(app),
                "announcement": f"{app['company']} is already in {target_stage}.",
            }

        app["stage"] = target_stage
        app["history"].append({
            "from_stage": previous,
            "to_stage": target_stage,
            "method": method,
            "changed_at": datetime.now(timezone.utc).isoformat(),
        })
        return {
            "success": True,
            "changed": True,
            "application": dict(app),
            "announcement": f"Moved {app['company']} from {previous} to {target_stage}.",
        }

    def move_step(self, app_id: str, direction: str) -> Dict[str, Any]:
        """Moves an application one stage forward ('next') or backward ('prev')."""
        if app_id not in self._applications:
            return {"success": False, "error": f"Application '{app_id}' not found."}

        current = self._applications[app_id]["stage"]
        idx = self.stages.index(current)
        if direction == "next":
            if idx >= len(self.stages) - 1:
                return {"success": False, "error": f"'{current}' is already the final stage."}
            return self.move_to_stage(app_id, self.stages[idx + 1], method="keyboard_next")
        if direction == "prev":
            if idx <= 0:
                return {"success": False, "error": f"'{current}' is already the first stage."}
            return self.move_to_stage(app_id, self.stages[idx - 1], method="keyboard_prev")
        return {"success": False, "error": "direction must be 'next' or 'prev'."}

    def get_accessible_actions(self, app_id: str) -> Dict[str, Any]:
        if app_id not in self._applications:
            return {"success": False, "error": f"Application '{app_id}' not found."}
        current = self._applications[app_id]["stage"]
        idx = self.stages.index(current)
        return {
            "success": True,
            "current_stage": current,
            "can_move_prev": idx > 0,
            "can_move_next": idx < len(self.stages) - 1,
            "available_stages": list(self.stages),
        }
