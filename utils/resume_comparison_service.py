"""
Compatibility alias module for `services.resume_comparison_service` (#ReduceCoupling).
"""

from services.resume_comparison_service import (
    compute_resume_text_diff,
    get_session_comparison_state,
    save_session_comparison_state,
    reset_session_comparison_state,
)

__all__ = [
    "compute_resume_text_diff",
    "get_session_comparison_state",
    "save_session_comparison_state",
    "reset_session_comparison_state",
]
