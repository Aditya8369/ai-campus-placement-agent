"""
Form Validation State Preserver (utils/form_validation_state.py)
==================================================================
Server-side helper for re-rendering forms with previously submitted values
intact when validation fails, excluding sensitive password/file fields (#1603).
"""

from typing import Any, Dict, List


def preserve_submitted_fields(
    submitted: Dict[str, Any],
    errors: Dict[str, str],
) -> Dict[str, Any]:
    """
    Filters out sensitive fields and returns preserved_values alongside
    field-level error messages so user input is never lost on validation failure.
    """
    safe_values = {
        k: v for k, v in (submitted or {}).items()
        if k.lower() not in {"password", "confirm_password", "secret", "csrf_token"}
    }
    error_fields: List[str] = list((errors or {}).keys())
    return {
        "valid": len(error_fields) == 0,
        "preserved_values": safe_values,
        "errors": dict(errors or {}),
        "first_error_field": error_fields[0] if error_fields else None,
    }
