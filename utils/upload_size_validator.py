"""Upload file size validation with clear, actionable user messages.

Ensures resumes exceeding the configured upload limit are rejected cleanly
with the exact allowed limit and practical suggestions to reduce file size.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


DEFAULT_MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


@dataclass(frozen=True)
class UploadSizeValidationResult:
    """Result of validating an uploaded resume's byte size."""

    allowed: bool
    file_size_bytes: int
    max_size_bytes: int
    http_status: int
    error_code: str = ""
    message: str = ""
    suggestion: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize validation result for API JSON responses."""
        return {
            "allowed": self.allowed,
            "file_size_bytes": self.file_size_bytes,
            "max_size_bytes": self.max_size_bytes,
            "http_status": self.http_status,
            "error_code": self.error_code,
            "message": self.message,
            "suggestion": self.suggestion,
        }


def format_file_size(num_bytes: int) -> str:
    """Format a byte count into a human-readable KB or MB string."""
    size = max(0, int(num_bytes))
    if size >= 1024 * 1024:
        mb = size / (1024 * 1024)
        return f"{mb:.1f} MB" if mb % 1 else f"{int(mb)} MB"
    if size >= 1024:
        kb = size / 1024
        return f"{kb:.1f} KB" if kb % 1 else f"{int(kb)} KB"
    return f"{size} bytes"


def validate_upload_size(
    file_size_bytes: Optional[int],
    max_size_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
    filename: str = "",
) -> UploadSizeValidationResult:
    """Validate whether an uploaded resume fits within the configured size limit."""
    if max_size_bytes <= 0:
        raise ValueError("max_size_bytes must be a positive integer.")

    if file_size_bytes is None or int(file_size_bytes) < 0:
        return UploadSizeValidationResult(
            allowed=False,
            file_size_bytes=0,
            max_size_bytes=max_size_bytes,
            http_status=400,
            error_code="invalid_file_size",
            message="Could not determine the uploaded file size.",
            suggestion="Please re-select your resume file and try uploading again.",
        )

    size = int(file_size_bytes)
    if size == 0:
        return UploadSizeValidationResult(
            allowed=False,
            file_size_bytes=0,
            max_size_bytes=max_size_bytes,
            http_status=400,
            error_code="empty_file",
            message="The uploaded file is empty (0 bytes).",
            suggestion="Please upload a valid non-empty PDF or DOCX resume.",
        )

    if size > max_size_bytes:
        limit_str = format_file_size(max_size_bytes)
        actual_str = format_file_size(size)
        name_prefix = f"'{filename}' " if filename else "The uploaded resume "
        return UploadSizeValidationResult(
            allowed=False,
            file_size_bytes=size,
            max_size_bytes=max_size_bytes,
            http_status=413,
            error_code="file_too_large",
            message=(
                f"{name_prefix}is {actual_str}, which exceeds the maximum allowed "
                f"upload limit of {limit_str}."
            ),
            suggestion=(
                "Compress embedded images, export the PDF at standard resolution, "
                "or remove unnecessary graphics to reduce the file size."
            ),
        )

    return UploadSizeValidationResult(
        allowed=True,
        file_size_bytes=size,
        max_size_bytes=max_size_bytes,
        http_status=200,
        error_code="",
        message="",
        suggestion="",
    )
