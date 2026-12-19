"""Detector for near-duplicate or misspelled filenames in the repository."""

from __future__ import annotations

import difflib
from typing import Iterable, List, Tuple


def find_near_duplicate_filenames(
    filenames: Iterable[str],
    similarity_threshold: float = 0.85,
) -> List[Tuple[str, str]]:
    """Return pairs of filenames that are likely misspelled duplicates."""
    names = sorted({str(n).strip() for n in (filenames or []) if str(n).strip()})
    pairs: List[Tuple[str, str]] = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            ratio = difflib.SequenceMatcher(None, names[i].lower(), names[j].lower()).ratio()
            if ratio >= similarity_threshold:
                pairs.append((names[i], names[j]))
    return pairs
