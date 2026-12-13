"""
Accessible Validation Error Formatter (utils/accessible_validation_errors.py)
=============================================================================
Ensures form validation errors are identifiable without relying on color alone
by pairing every error with an explicit text prefix ("Error:"), icon identifier,
`aria-invalid="true"`, and `aria-describedby` linkage (#1600).
"""

from typing import Any, Dict, List


def format_accessible_field_error(field_id: str, message: str) -> Dict[str, Any]:
    error_id = f"{field_id}-error"
    clean_msg = (message or "Invalid value.").strip()
    if not clean_msg.lower().startswith("error:"):
        display_text = f"Error: {clean_msg}"
    else:
        display_text = clean_msg

    return {
        "field_id": field_id,
        "error_id": error_id,
        "icon": "alert-circle",
        "prefix": "Error:",
        "display_text": display_text,
        "input_attributes": {
            "aria-invalid": "true",
            "aria-describedby": error_id,
        },
        "error_attributes": {
            "id": error_id,
            "role": "alert",
        },
    }


def format_validation_summary(errors: Dict[str, str]) -> Dict[str, Any]:
    items: List[Dict[str, Any]] = [
        format_accessible_field_error(field_id, msg)
        for field_id, msg in (errors or {}).items()
    ]
    return {
        "has_errors": len(items) > 0,
        "error_count": len(items),
        "errors": items,
        "summary_heading": f"Please fix {len(items)} validation error(s) below:" if items else "",
    }
