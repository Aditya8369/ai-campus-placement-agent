"""Canonical technology name & spelling consistency checker for resumes."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Set, Tuple


DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "tech_canonical_names.json"
_URL_OR_EMAIL_RE = re.compile(r"(?:https?://\S+|www\.\S+|\S+@\S+)", re.IGNORECASE)


def load_tech_dictionary(data_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    Load canonical technology names and known misspellings from JSON data file.
    """
    path = Path(data_path) if data_path else DEFAULT_DATA_PATH
    if not path.is_file():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        entries = raw.get("technologies", [])
    elif isinstance(raw, list):
        entries = raw
    else:
        return []

    cleaned: List[Dict[str, Any]] = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        canonical = str(item.get("canonical", "")).strip()
        misspellings = [
            str(m).strip()
            for m in (item.get("misspellings") or [])
            if str(m).strip() and str(m).strip() != canonical
        ]
        if canonical:
            cleaned.append({"canonical": canonical, "misspellings": misspellings})
    return cleaned


def _mask_urls_and_emails(line: str) -> str:
    """Replace URLs and email addresses with spaces of equal length to avoid false flags."""
    return _URL_OR_EMAIL_RE.sub(lambda m: " " * len(m.group(0)), line)


def check_tech_spelling(
    resume_text: str,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Check ``resume_text`` against ``data/tech_canonical_names.json`` for:
    1. Known misspellings / casing errors (with line number and suggested canonical form)
    2. Inconsistent variants of the same technology within one resume

    Uses whole-token boundaries so substrings inside other words (e.g. ``java`` in
    ``javascript``) never trigger false positives.
    """
    if not resume_text or not resume_text.strip():
        return {
            "total_mismatches": 0,
            "total_inconsistencies": 0,
            "has_issues": False,
            "mismatches": [],
            "inconsistencies": [],
        }

    entries = load_tech_dictionary(data_path=data_path)
    # Build lookup of surface form -> (canonical, is_canonical)
    # Sort longest surface forms first so compound names match before substrings.
    term_records: List[Tuple[str, str, bool]] = []
    for entry in entries:
        canonical = entry["canonical"]
        term_records.append((canonical, canonical, True))
        for bad in entry["misspellings"]:
            term_records.append((bad, canonical, False))

    term_records.sort(key=lambda t: len(t[0]), reverse=True)

    compiled_patterns: List[Tuple[re.Pattern[str], str, str, bool]] = []
    for surface, canonical, is_canonical in term_records:
        pattern = re.compile(
            rf"(?<![A-Za-z0-9_]){re.escape(surface)}(?![A-Za-z0-9_])"
        )
        compiled_patterns.append((pattern, surface, canonical, is_canonical))

    mismatches: List[Dict[str, Any]] = []
    seen_variants: Dict[str, Set[str]] = {}
    seen_lines: Dict[str, Set[int]] = {}

    for line_num, raw_line in enumerate(resume_text.splitlines(), start=1):
        masked_line = _mask_urls_and_emails(raw_line)
        occupied_spans: List[Tuple[int, int]] = []

        for pattern, surface, canonical, is_canonical in compiled_patterns:
            for match in pattern.finditer(masked_line):
                start, end = match.span()
                if any(not (end <= s or start >= e) for s, e in occupied_spans):
                    continue
                occupied_spans.append((start, end))

                seen_variants.setdefault(canonical, set()).add(surface)
                seen_lines.setdefault(canonical, set()).add(line_num)

                if not is_canonical:
                    mismatches.append({
                        "line": line_num,
                        "found": surface,
                        "suggested": canonical,
                        "line_text": raw_line.strip(),
                    })

    inconsistencies: List[Dict[str, Any]] = []
    for canonical, variants in sorted(seen_variants.items()):
        if len(variants) > 1:
            sorted_variants = sorted(variants)
            inconsistencies.append({
                "canonical": canonical,
                "variants": sorted_variants,
                "lines": sorted(seen_lines.get(canonical, set())),
                "message": (
                    f"Inconsistent variants of {canonical} found ({', '.join(sorted_variants)}). "
                    f"Use '{canonical}' consistently."
                ),
            })

    return {
        "total_mismatches": len(mismatches),
        "total_inconsistencies": len(inconsistencies),
        "has_issues": bool(mismatches or inconsistencies),
        "mismatches": mismatches,
        "inconsistencies": inconsistencies,
    }
