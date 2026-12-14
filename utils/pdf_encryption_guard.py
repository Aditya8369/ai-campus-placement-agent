"""Detection and graceful handling for password-protected (encrypted) PDFs.

Prevents PDF text extraction from crashing on encrypted documents and returns
a clear, plain-language message explaining that an unlocked PDF or DOCX is
required.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class PDFEncryptionCheckResult:
    """Result of checking whether a PDF is password-protected or encrypted."""

    is_encrypted: bool
    can_extract: bool
    http_status: int
    error_code: str = ""
    message: str = ""
    instructions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize check result for API JSON responses."""
        return {
            "is_encrypted": self.is_encrypted,
            "can_extract": self.can_extract,
            "http_status": self.http_status,
            "error_code": self.error_code,
            "message": self.message,
            "instructions": list(self.instructions),
        }


def is_pdf_bytes_encrypted(pdf_bytes: bytes) -> bool:
    """Inspect raw PDF bytes for encryption markers without crashing."""
    if not pdf_bytes:
        return False
    return b"/Encrypt" in pdf_bytes


def check_pdf_encryption_status(
    pdf_bytes: bytes = b"",
    reader_is_encrypted: bool = False,
    exception_message: str = "",
) -> PDFEncryptionCheckResult:
    """Determine if a PDF is password-protected and return user-friendly guidance."""
    lowered_exc = (exception_message or "").lower()
    exc_indicates_encrypted = any(
        token in lowered_exc
        for token in ("encrypted", "password", "file has not been decrypted", "decryption")
    )

    if reader_is_encrypted or exc_indicates_encrypted or is_pdf_bytes_encrypted(pdf_bytes):
        return PDFEncryptionCheckResult(
            is_encrypted=True,
            can_extract=False,
            http_status=422,
            error_code="pdf_password_protected",
            message=(
                "This PDF is password-protected or encrypted, so its text cannot be read. "
                "Please upload an unlocked PDF or a DOCX file."
            ),
            instructions=[
                "Open the PDF in your viewer, print or export it as a new PDF without password protection.",
                "Or upload an unencrypted .docx version of your resume.",
            ],
        )

    return PDFEncryptionCheckResult(
        is_encrypted=False,
        can_extract=True,
        http_status=200,
        error_code="",
        message="",
        instructions=[],
    )
