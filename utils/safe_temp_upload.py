"""
Safe Temporary Upload Storage Guard (utils/safe_temp_upload.py)
===============================================================
Restricts temporary upload storage to a dedicated, canonicalized sandbox
directory, blocking path traversal, symlink escapes, and unsafe extensions,
and providing a context manager that guarantees cleanup (#1587).
"""

import contextlib
import os
import re
import uuid
from typing import Iterator, Optional

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".txt"}


class UnsafeUploadPathError(ValueError):
    """Raised when an upload path attempts to escape the allowed temp directory."""


def resolve_safe_upload_path(
    base_temp_dir: str,
    original_filename: str,
    allowed_extensions: Optional[set] = None,
) -> str:
    """
    Canonicalizes `base_temp_dir` and returns a unique, traversal-proof file
    path inside it.
    """
    exts = allowed_extensions or ALLOWED_UPLOAD_EXTENSIONS
    root = os.path.realpath(base_temp_dir)
    os.makedirs(root, exist_ok=True)

    raw_name = (original_filename or "").replace("\\", "/").split("/")[-1].strip()
    _, ext = os.path.splitext(raw_name)
    ext = ext.lower()
    if ext not in exts:
        raise UnsafeUploadPathError(
            f"Unsupported upload extension '{ext}'. Allowed: {sorted(exts)}."
        )

    safe_name = f"upload_{uuid.uuid4().hex[:16]}{ext}"
    candidate = os.path.realpath(os.path.join(root, safe_name))
    if os.path.commonpath([root, candidate]) != root:
        raise UnsafeUploadPathError("Resolved upload path escapes the temporary directory.")

    return candidate


def validate_existing_temp_path(base_temp_dir: str, target_path: str) -> str:
    """Verifies that an existing path is strictly inside `base_temp_dir`."""
    root = os.path.realpath(base_temp_dir)
    resolved = os.path.realpath(target_path)
    if os.path.commonpath([root, resolved]) != root or resolved == root:
        raise UnsafeUploadPathError(
            f"Path '{target_path}' is outside the allowed temporary upload directory."
        )
    if os.path.islink(target_path):
        raise UnsafeUploadPathError("Symbolic links are not permitted in temporary uploads.")
    return resolved


@contextlib.contextmanager
def managed_temp_upload(
    base_temp_dir: str,
    original_filename: str,
    data: bytes,
) -> Iterator[str]:
    """
    Writes `data` to a safe temporary upload path and guarantees removal
    when the context exits (even if an exception occurs).
    """
    path = resolve_safe_upload_path(base_temp_dir, original_filename)
    try:
        with open(path, "wb") as f:
            f.write(data)
        yield path
    finally:
        if os.path.exists(path):
            os.remove(path)
