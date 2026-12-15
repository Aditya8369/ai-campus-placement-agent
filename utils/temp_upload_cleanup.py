"""Safe temporary upload context manager and stale-file sweeper.

Ensures temporary resume files are removed even when requests are interrupted,
raise exceptions, or time out, and provides a sweeper for orphaned files left
behind by unexpected worker termination.
"""

from __future__ import annotations

import os
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator, List, Optional


DEFAULT_ORPHAN_MAX_AGE_SECONDS = 1800  # 30 minutes


@dataclass(frozen=True)
class CleanupReport:
    """Summary of orphaned temporary upload cleanup."""

    scanned: int
    removed: int
    skipped_recent: int
    errors: int


@contextmanager
def managed_temp_upload(
    data: bytes,
    suffix: str = ".tmp",
    prefix: str = "resume_upload_",
    directory: Optional[str] = None,
) -> Iterator[str]:
    """Write uploaded bytes to a temporary file and always delete it on exit."""
    fd, path = tempfile.mkstemp(prefix=prefix, suffix=suffix, dir=directory)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        yield path
    finally:
        safe_remove_file(path)


def safe_remove_file(path: str) -> bool:
    """Remove a file if it exists, returning True if removed and False otherwise."""
    if not path:
        return False
    try:
        if os.path.exists(path):
            os.remove(path)
            return True
    except OSError:
        return False
    return False


def sweep_orphaned_temp_uploads(
    directory: str,
    prefix: str = "resume_upload_",
    max_age_seconds: int = DEFAULT_ORPHAN_MAX_AGE_SECONDS,
    now: Optional[float] = None,
) -> CleanupReport:
    """Remove orphaned temporary upload files older than `max_age_seconds`."""
    if not directory or not os.path.isdir(directory):
        return CleanupReport(scanned=0, removed=0, skipped_recent=0, errors=0)

    current_time = float(now if now is not None else time.time())
    scanned = 0
    removed = 0
    skipped_recent = 0
    errors = 0

    for entry in os.listdir(directory):
        if prefix and not entry.startswith(prefix):
            continue
        full_path = os.path.join(directory, entry)
        if not os.path.isfile(full_path):
            continue
        scanned += 1
        try:
            mtime = os.path.getmtime(full_path)
            if (current_time - mtime) >= max_age_seconds:
                os.remove(full_path)
                removed += 1
            else:
                skipped_recent += 1
        except OSError:
            errors += 1

    return CleanupReport(
        scanned=scanned,
        removed=removed,
        skipped_recent=skipped_recent,
        errors=errors,
    )
