"""
Temporary Upload Filename Limiter (utils/temp_filename_limiter.py)
==================================================================
Enforces a strict maximum filename length (default 80 chars), strips unsafe
characters, and preserves the file extension before storing temporary resume
uploads (#1579).
"""

import os
import re
import uuid

MAX_TEMP_FILENAME_LENGTH = 80


def build_bounded_temp_filename(
    original_filename: str,
    max_length: int = MAX_TEMP_FILENAME_LENGTH,
) -> str:
    raw = (original_filename or "resume.pdf").replace("\\", "/").split("/")[-1].strip()
    stem, ext = os.path.splitext(raw)
    safe_ext = re.sub(r"[^a-zA-Z0-9.]", "", ext).lower() or ".pdf"
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", stem).strip("_-") or "resume"

    prefix = f"{uuid.uuid4().hex[:8]}_"
    budget = max(8, max_length - len(prefix) - len(safe_ext))
    bounded_stem = safe_stem[:budget]
    return f"{prefix}{bounded_stem}{safe_ext}"
