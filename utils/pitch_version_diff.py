"""Version comparison helpers for student introduction pitches.

Computes word-count deltas, added/removed sentences, and side-by-side
diff segments so students can compare an earlier pitch draft with a new
one while staying in control of which version they keep.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class PitchComparisonResult:
    """Comparison summary between two introduction pitch drafts."""

    previous_word_count: int
    new_word_count: int
    word_delta: int
    added_lines: List[str] = field(default_factory=list)
    removed_lines: List[str] = field(default_factory=list)
    unchanged_lines: List[str] = field(default_factory=list)
    has_changes: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Serialize pitch comparison for UI rendering."""
        return {
            "previous_word_count": self.previous_word_count,
            "new_word_count": self.new_word_count,
            "word_delta": self.word_delta,
            "added_lines": list(self.added_lines),
            "removed_lines": list(self.removed_lines),
            "unchanged_lines": list(self.unchanged_lines),
            "has_changes": self.has_changes,
        }


def compare_pitch_versions(previous_draft: str, new_draft: str) -> PitchComparisonResult:
    """Compare two introduction pitch drafts and return structured line/word diffs."""
    prev_text = (previous_draft or "").strip()
    new_text = (new_draft or "").strip()

    prev_words = len(prev_text.split()) if prev_text else 0
    new_words = len(new_text.split()) if new_text else 0

    prev_lines = [line.strip() for line in prev_text.splitlines() if line.strip()]
    new_lines = [line.strip() for line in new_text.splitlines() if line.strip()]

    added: List[str] = []
    removed: List[str] = []
    unchanged: List[str] = []

    for diff_line in difflib.ndiff(prev_lines, new_lines):
        if diff_line.startswith("+ "):
            added.append(diff_line[2:])
        elif diff_line.startswith("- "):
            removed.append(diff_line[2:])
        elif diff_line.startswith("  "):
            unchanged.append(diff_line[2:])

    return PitchComparisonResult(
        previous_word_count=prev_words,
        new_word_count=new_words,
        word_delta=new_words - prev_words,
        added_lines=added,
        removed_lines=removed,
        unchanged_lines=unchanged,
        has_changes=bool(added or removed),
    )
