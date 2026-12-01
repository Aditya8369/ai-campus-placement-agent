"""
Compatibility alias module for `services.saved_jobs_service` (#ReduceCoupling).
"""

from services.saved_jobs_service import (
    validate_and_sanitize_saved_job_fields,
    list_saved_job_descriptions,
    get_saved_job_description,
    create_new_saved_job_description,
    update_existing_saved_job_description,
    delete_existing_saved_job_description,
    extract_job_description_from_url_service,
)

__all__ = [
    "validate_and_sanitize_saved_job_fields",
    "list_saved_job_descriptions",
    "get_saved_job_description",
    "create_new_saved_job_description",
    "update_existing_saved_job_description",
    "delete_existing_saved_job_description",
    "extract_job_description_from_url_service",
]
