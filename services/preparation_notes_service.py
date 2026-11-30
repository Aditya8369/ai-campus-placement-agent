"""
Interview Preparation Notes Service (#ReduceCoupling).
======================================================
Encapsulates preparation notes query filtering, category statistics,
validation, and persistence, decoupling `routes/interview.py`.
"""

import logging
from typing import Dict, Any, List, Optional
from utils.database import (
    get_preparation_notes,
    get_preparation_note_by_id,
    create_preparation_note,
    update_preparation_note,
    delete_preparation_note,
    get_note_category_counts,
)

logger = logging.getLogger(__name__)


def list_preparation_notes(
    student_id: str,
    category_filter: str = "All",
    search_query: str = "",
) -> List[Dict[str, Any]]:
    """Retrieves notes for a student filtered by category and search keyword."""
    if not student_id:
        return []
    return get_preparation_notes(
        student_id=student_id,
        category_filter=(category_filter or "All").strip(),
        search_query=(search_query or "").strip(),
    )


def get_preparation_note(note_id: str, student_id: str) -> Optional[Dict[str, Any]]:
    """Fetches a single preparation note enforcing student ownership."""
    if not note_id or not student_id:
        return None
    return get_preparation_note_by_id(note_id=str(note_id), student_id=student_id)


def get_note_categories_summary(student_id: str) -> Dict[str, int]:
    """Returns note counts grouped by category for the given student."""
    if not student_id:
        return {}
    return get_note_category_counts(student_id)


def create_preparation_note_service(
    student_id: str,
    title: str,
    description: str,
    category: str = "Technical",
) -> Dict[str, Any]:
    """Validates and creates a new preparation note."""
    clean_title = (title or "").strip()
    clean_desc = (description or "").strip()
    clean_cat = (category or "Technical").strip()

    if not clean_title or not clean_desc:
        raise ValueError("Note title and description are required.")

    return create_preparation_note(
        student_id=student_id,
        title=clean_title,
        description=clean_desc,
        category=clean_cat,
    )


def update_preparation_note_service(
    note_id: str,
    student_id: str,
    title: str,
    description: str,
    category: str = "Technical",
) -> Optional[Dict[str, Any]]:
    """Validates ownership and updates an existing preparation note."""
    existing = get_preparation_note(note_id=note_id, student_id=student_id)
    if not existing:
        return None

    clean_title = (title or "").strip() or existing.get("title", "")
    clean_desc = (description or "").strip() or existing.get("description", "")
    clean_cat = (category or "").strip() or existing.get("category", "Technical")

    return update_preparation_note(
        note_id=str(note_id),
        student_id=student_id,
        title=clean_title,
        description=clean_desc,
        category=clean_cat,
    )


def delete_preparation_note_service(note_id: str, student_id: str) -> bool:
    """Validates ownership and permanently deletes a preparation note."""
    existing = get_preparation_note(note_id=note_id, student_id=student_id)
    if not existing:
        return False
    return delete_preparation_note(note_id=str(note_id), student_id=student_id)
