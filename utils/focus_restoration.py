"""
Focus Restoration Subsystem (utils/focus_restoration.py)
=========================================================
Server-side metadata & helper for dialog focus restoration accessibility standards (Issue #830).
"""

from typing import Dict, Any, List


def get_accessible_dialog_config(dialog_id: str, trigger_element_id: str) -> Dict[str, Any]:
    """
    Returns accessibility attributes (aria-modal, focus trapping, return focus target) for client rendering.
    """
    if not dialog_id or not trigger_element_id:
        return {"success": False, "error": "dialog_id and trigger_element_id are required"}

    return {
        "success": True,
        "dialog_id": dialog_id,
        "trigger_element_id": trigger_element_id,
        "accessibility_attributes": {
            "role": "dialog",
            "aria_modal": "true",
            "data_restore_focus_target": trigger_element_id,
        },
    }
