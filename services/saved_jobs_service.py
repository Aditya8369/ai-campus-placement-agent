"""
Saved Job Descriptions & Link Extraction Service (#ReduceCoupling).
===================================================================
Decouples job description management and external URL extraction
from large route handlers in `routes/analysis.py`.
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from utils.database import (
    create_saved_job_description,
    get_saved_job_descriptions,
    get_saved_job_description_by_id,
    update_saved_job_description,
    delete_saved_job_description,
    count_saved_job_descriptions,
)
from utils.job_url_extractor import (
    extract_job_description_from_url,
    SSRFSecurityError,
    JobURLExtractionError,
)

logger = logging.getLogger(__name__)


def validate_and_sanitize_saved_job_fields(payload: Any) -> Tuple[Optional[Dict[str, str]], Optional[str]]:
    """
    Extracts, normalizes, and validates job description form/API payloads.
    Returns (cleaned_dict, None) on success or (None, error_message) on failure.
    """
    if not payload:
        return None, "Empty payload provided."

    data = payload if isinstance(payload, dict) else payload.to_dict() if hasattr(payload, "to_dict") else dict(payload)

    values = {
        "company_name": (data.get("company_name") or data.get("company") or "").strip(),
        "role_title": (data.get("role_title") or data.get("title") or "").strip(),
        "source": (data.get("source") or data.get("source_url") or "Manual").strip(),
        "description": (data.get("description") or data.get("job_description") or "").strip(),
        "notes": (data.get("notes") or "").strip(),
    }

    if not values["company_name"] or not values["role_title"] or not values["source"] or not values["description"]:
        return None, "Company, role title, source, and job description are required."

    if len(values["description"]) > 15000:
        return None, "Job descriptions must be 15,000 characters or fewer."

    if len(values["notes"]) > 5000:
        return None, "Notes must be 5,000 characters or fewer."

    return values, None


def list_saved_job_descriptions(student_id: str) -> List[Dict[str, Any]]:
    """Retrieves all saved job descriptions for a student."""
    if not student_id:
        return []
    return get_saved_job_descriptions(student_id)


def get_saved_job_description(saved_id: Any, student_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a single saved job description ensuring student ownership."""
    if not saved_id or not student_id:
        return None
    return get_saved_job_description_by_id(saved_id, student_id)


def create_new_saved_job_description(student_id: str, fields: Dict[str, Any]) -> Dict[str, Any]:
    """Persists a new saved job description."""
    return create_saved_job_description(student_id=student_id, **fields)


def update_existing_saved_job_description(saved_id: Any, student_id: str, fields: Dict[str, Any]) -> bool:
    """Updates an existing saved job description ensuring student ownership."""
    return update_saved_job_description(saved_id, student_id, **fields)


def delete_existing_saved_job_description(saved_id: Any, student_id: str) -> bool:
    """Deletes an existing saved job description ensuring student ownership."""
    return delete_saved_job_description(saved_id, student_id)


def extract_job_description_from_url_service(url: str) -> Dict[str, Any]:
    """
    Safely fetches and extracts job description text from an external posting link.
    Propagates SSRFSecurityError and JobURLExtractionError for specific HTTP mapping.
    """
    cleaned_url = (url or "").strip()
    if not cleaned_url:
        raise ValueError("Please provide a valid job posting link.")
    return extract_job_description_from_url(cleaned_url)
