"""State manager for file upload validation to prevent stale status on replacement.

Ensures that selecting a new resume file immediately clears any previous
file's validation result, errors, or warnings so only the current file's
validation status is shown.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class UploadValidationState:
    """Tracks validation state for the currently selected upload."""

    selection_token: int = 0
    filename: Optional[str] = None
    file_size_bytes: Optional[int] = None
    status: str = "idle"  # "idle", "validating", "valid", "invalid"
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def reset_for_new_file(self, filename: str, file_size_bytes: Optional[int] = None) -> int:
        """Reset prior validation state when a new file is selected and return new token."""
        self.selection_token += 1
        self.filename = filename
        self.file_size_bytes = file_size_bytes
        self.status = "validating"
        self.errors = []
        self.warnings = []
        return self.selection_token

    def apply_validation_result(
        self,
        token: int,
        is_valid: bool,
        errors: Optional[List[str]] = None,
        warnings: Optional[List[str]] = None,
    ) -> bool:
        """Apply validation results only if `token` matches the active selection.

        Returns True if applied, or False if the result was stale (file replaced).
        """
        if token != self.selection_token:
            return False
        self.status = "valid" if is_valid else "invalid"
        self.errors = list(errors or [])
        self.warnings = list(warnings or [])
        return True

    def clear(self) -> None:
        """Clear all selection and validation state."""
        self.selection_token += 1
        self.filename = None
        self.file_size_bytes = None
        self.status = "idle"
        self.errors = []
        self.warnings = []

    def to_dict(self) -> Dict[str, Any]:
        """Serialize current validation state for UI rendering."""
        return {
            "selection_token": self.selection_token,
            "filename": self.filename,
            "file_size_bytes": self.file_size_bytes,
            "status": self.status,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
        }
