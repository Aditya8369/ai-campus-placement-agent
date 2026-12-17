"""
Shared helper for loading and privacy-auditing synthetic resume fixtures (#1991).

All resume text files under `tests/fixtures/resumes/` contain strictly fabricated
synthetic data with zero real personal information.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple

RESUMES_FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "resumes"
RESUMES_README_PATH = RESUMES_FIXTURES_DIR / "README.md"

SYNTHETIC_RESUME_FIXTURES: Dict[str, str] = {
    "fresher_resume.txt": "fresher",
    "experienced_resume.txt": "experienced",
    "non_it_resume.txt": "non_it",
    "short_resume.txt": "short",
    "long_resume.txt": "long",
    "many_projects_resume.txt": "many_projects",
    "missing_sections_resume.txt": "missing_sections",
    "core_ece_resume.txt": "core_ece",
}

LAYOUT_RESUME_FIXTURES: Tuple[str, ...] = (
    "single_column_resume.txt",
    "two_column_resume.txt",
    "table_resume.txt",
    "no_headings_resume.txt",
)

_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")
_ALLOWED_EMAIL_PREFIXES = ("example.", "test.")


def load_resume_fixture(filename: str) -> str:
    """Loads UTF-8 text content from `tests/fixtures/resumes/<filename>`."""
    target = RESUMES_FIXTURES_DIR / filename
    if not target.is_file():
        raise FileNotFoundError(f"Resume fixture not found: {target}")
    return target.read_text(encoding="utf-8")


def list_resume_fixtures(include_layouts: bool = True) -> List[str]:
    """Returns sorted `.txt` resume fixture filenames available in `tests/fixtures/resumes/`."""
    names = [
        p.name
        for p in sorted(RESUMES_FIXTURES_DIR.glob("*.txt"))
        if p.is_file() and (include_layouts or p.name not in LAYOUT_RESUME_FIXTURES)
    ]
    return names


def load_all_resume_fixtures(include_layouts: bool = True) -> Dict[str, str]:
    """Returns a `{filename: content}` dictionary for resume fixtures."""
    return {name: load_resume_fixture(name) for name in list_resume_fixtures(include_layouts=include_layouts)}


def audit_fixture_privacy(text: str, filename: str = "") -> List[str]:
    """
    Checks that a resume fixture uses only fictional RFC 2606 example emails
    and fictitious 555-exchange phone numbers, returning any violations.
    """
    label = filename or "<fixture>"
    violations: List[str] = []

    emails = _EMAIL_RE.findall(text)
    if not emails:
        violations.append(f"{label}: missing fictional @example.* / @test.* contact email")
    for email in emails:
        domain = email.split("@", 1)[1].lower()
        if not any(domain.startswith(prefix) for prefix in _ALLOWED_EMAIL_PREFIXES):
            violations.append(f"{label}: non-fictional email domain '{domain}' in '{email}'")

    phones = _PHONE_RE.findall(text)
    for phone in phones:
        if "555" not in phone:
            violations.append(f"{label}: phone number without fictional 555 exchange: '{phone}'")

    return violations
