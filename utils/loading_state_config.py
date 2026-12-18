"""Loading-state metadata for slow asynchronous user actions."""

from __future__ import annotations

from typing import Dict


SLOW_ACTION_LABELS: Dict[str, str] = {
    "analyze_resume": "Analyzing your resume and matching skills...",
    "generate_roadmap": "Building your personalized preparation roadmap...",
    "export_pdf": "Generating your PDF report...",
    "evaluate_interview": "Evaluating your interview response...",
}


def get_loading_state_config(action_key: str, is_loading: bool) -> Dict[str, object]:
    """Return button label, disabled state, and aria-busy for slow actions."""
    loading_text = SLOW_ACTION_LABELS.get(action_key, "Processing your request...")
    return {
        "is_loading": bool(is_loading),
        "button_disabled": bool(is_loading),
        "aria_busy": "true" if is_loading else "false",
        "status_message": loading_text if is_loading else "",
    }
