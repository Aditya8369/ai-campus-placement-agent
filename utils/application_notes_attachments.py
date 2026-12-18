"""Application notes and safe attachment metadata helpers."""

from __future__ import annotations

from typing import Any, Dict, List


ALLOWED_ATTACHMENT_EXTENSIONS = (".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg")


def attach_note_and_file_metadata(
    application: Dict[str, Any],
    note: str = "",
    attachment_filename: str = "",
) -> Dict[str, Any]:
    """Attach a note and validated attachment filename to an application copy."""
    updated = dict(application or {})
    if note and note.strip():
        updated["note"] = note.strip()[:2000]
    if attachment_filename and attachment_filename.strip():
        fname = attachment_filename.strip()
        if not fname.lower().endswith(ALLOWED_ATTACHMENT_EXTENSIONS):
            raise ValueError(f"Unsupported attachment type for '{fname}'.")
        attachments: List[str] = list(updated.get("attachments") or [])
        attachments.append(fname)
        updated["attachments"] = attachments
    return updated
