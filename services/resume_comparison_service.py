"""
Resume Comparison & Session Diff Service (#ReduceCoupling).
===========================================================
Decouples in-session and longitudinal resume version comparison
from `routes/analysis.py`.
"""

import logging
from typing import Dict, Any, Optional
from utils.session_resume_comparator import (
    compare_resume_versions,
    get_session_comparison,
    store_session_comparison,
    clear_session_comparison,
)

logger = logging.getLogger(__name__)


def compute_resume_text_diff(
    text_v1: str,
    text_v2: str,
    filename_v1: str = "Version 1",
    filename_v2: str = "Version 2",
    target_role: str = "Software Engineer",
    job_description: str = "",
) -> Dict[str, Any]:
    """
    Computes a comprehensive comparison between two resume texts,
    identifying added/removed skills, section-by-section diffs,
    and readiness score changes without any database writes.
    """
    return compare_resume_versions(
        text_v1=text_v1,
        text_v2=text_v2,
        filename_v1=filename_v1,
        filename_v2=filename_v2,
        target_role=target_role,
        job_description=job_description,
    )


def get_session_comparison_state(session_key: str) -> Optional[Dict[str, Any]]:
    """Retrieves in-memory session comparison state."""
    if not session_key:
        return None
    return get_session_comparison(session_key)


def save_session_comparison_state(session_key: str, comparison_data: Dict[str, Any]) -> None:
    """Stores in-memory session comparison state."""
    if session_key and comparison_data:
        store_session_comparison(session_key, comparison_data)


def reset_session_comparison_state(session_key: str) -> bool:
    """Clears in-memory session comparison state."""
    if not session_key:
        return False
    return clear_session_comparison(session_key)
