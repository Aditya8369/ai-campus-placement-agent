"""Lightweight static hygiene checks for JavaScript modules."""

from __future__ import annotations

from typing import List


def check_js_hygiene(source: str) -> List[str]:
    """Flag common JS issues such as debugger statements or loose equality."""
    issues: List[str] = []
    for lineno, line in enumerate((source or "").splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("//"):
            continue
        if "debugger;" in stripped:
            issues.append(f"Line {lineno}: remove debugger statement.")
        if " == " in stripped and " === " not in stripped:
            issues.append(f"Line {lineno}: prefer strict equality (===).")
    return issues
