"""
Services Package for AI Campus Placement Agent.
==============================================
Encapsulates domain-specific business logic extracted from large route modules
to reduce coupling, improve testability, and provide clean service boundaries.
"""

from .saved_jobs_service import (
    validate_and_sanitize_saved_job_fields,
    list_saved_job_descriptions,
    get_saved_job_description,
    create_new_saved_job_description,
    update_existing_saved_job_description,
    delete_existing_saved_job_description,
    extract_job_description_from_url_service,
)
from .preparation_notes_service import (
    list_preparation_notes,
    get_preparation_note,
    create_preparation_note_service,
    update_preparation_note_service,
    delete_preparation_note_service,
    get_note_categories_summary,
)
from .resume_comparison_service import (
    compute_resume_text_diff,
    get_session_comparison_state,
    save_session_comparison_state,
    reset_session_comparison_state,
)

__all__ = [
    "validate_and_sanitize_saved_job_fields",
    "list_saved_job_descriptions",
    "get_saved_job_description",
    "create_new_saved_job_description",
    "update_existing_saved_job_description",
    "delete_existing_saved_job_description",
    "extract_job_description_from_url_service",
    "list_preparation_notes",
    "get_preparation_note",
    "create_preparation_note_service",
    "update_preparation_note_service",
    "delete_preparation_note_service",
    "get_note_categories_summary",
    "compute_resume_text_diff",
    "get_session_comparison_state",
    "save_session_comparison_state",
    "reset_session_comparison_state",
]
