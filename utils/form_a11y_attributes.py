"""Accessible form instruction and error association helpers.

Generates `aria-describedby`, `aria-invalid`, and `aria-errormessage` bindings
so screen readers announce field instructions on focus and validation errors
without excessive repetition.
"""

from __future__ import annotations

from typing import Dict, Optional


def build_accessible_field_attributes(
    field_id: str,
    has_instruction: bool = True,
    error_message: Optional[str] = None,
) -> Dict[str, str]:
    """Return ARIA attributes associating a form control with its help/error text."""
    hint_id = f"{field_id}-hint"
    error_id = f"{field_id}-error"
    described_by = []
    if has_instruction:
        described_by.append(hint_id)
    has_error = bool(error_message and str(error_message).strip())
    if has_error:
        described_by.append(error_id)

    attrs: Dict[str, str] = {
        "id": field_id,
        "aria-invalid": "true" if has_error else "false",
    }
    if described_by:
        attrs["aria-describedby"] = " ".join(described_by)
    if has_error:
        attrs["aria-errormessage"] = error_id
    return attrs
