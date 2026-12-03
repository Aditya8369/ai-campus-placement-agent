"""
Compatibility alias module for `services.preparation_notes_service` (#ReduceCoupling).
"""

from services.preparation_notes_service import (
    list_preparation_notes,
    get_preparation_note,
    create_preparation_note_service,
    update_preparation_note_service,
    delete_preparation_note_service,
    get_note_categories_summary,
)

__all__ = [
    "list_preparation_notes",
    "get_preparation_note",
    "create_preparation_note_service",
    "update_preparation_note_service",
    "delete_preparation_note_service",
    "get_note_categories_summary",
]
