"""Resume version naming and labeling helpers."""

from __future__ import annotations

from typing import Optional


def normalize_resume_version_name(
    version_name: Optional[str],
    target_role: str = "",
    version_number: int = 1,
) -> str:
    """Return a clean user-chosen version name or a sensible default."""
    cleaned = " ".join((version_name or "").split())[:80]
    if cleaned:
        return cleaned
    role = (target_role or "").strip()
    if role:
        return f"{role} Resume v{max(1, int(version_number))}"
    return f"Resume v{max(1, int(version_number))}"
