"""Speaking-time estimation and non-blocking duration warnings for pitches.

Estimates speaking duration from word count and speaking rate (WPM) and
warns students when a pitch is significantly longer (or shorter) than the
selected target duration, without blocking editing or saving.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


DEFAULT_WPM = 135


@dataclass(frozen=True)
class PitchDurationCheck:
    """Duration estimate and friendly non-blocking warning for an intro pitch."""

    word_count: int
    target_seconds: int
    estimated_seconds: int
    wpm: int
    is_too_long: bool
    is_too_short: bool
    can_save: bool
    warning_message: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize duration check for UI display."""
        return {
            "word_count": self.word_count,
            "target_seconds": self.target_seconds,
            "estimated_seconds": self.estimated_seconds,
            "wpm": self.wpm,
            "is_too_long": self.is_too_long,
            "is_too_short": self.is_too_short,
            "can_save": self.can_save,
            "warning_message": self.warning_message,
        }


def estimate_pitch_duration(
    pitch_text: str,
    target_seconds: int = 30,
    wpm: int = DEFAULT_WPM,
) -> PitchDurationCheck:
    """Estimate speaking time and return a friendly warning if well outside target."""
    safe_target = max(10, int(target_seconds))
    safe_wpm = max(80, min(220, int(wpm)))
    words = (pitch_text or "").strip().split()
    word_count = len(words)
    estimated_seconds = int(round((word_count / safe_wpm) * 60)) if word_count else 0

    too_long = estimated_seconds > int(safe_target * 1.25)
    too_short = word_count > 0 and estimated_seconds < int(safe_target * 0.5)

    if too_long:
        warning = (
            f"At ~{safe_wpm} words/min, this {word_count}-word pitch takes about "
            f"{estimated_seconds}s, which is longer than your {safe_target}s target. "
            "You can still save it or trim a few sentences."
        )
    elif too_short:
        warning = (
            f"This {word_count}-word pitch (~{estimated_seconds}s) is much shorter than "
            f"your {safe_target}s target. Consider adding a concrete project or achievement."
        )
    else:
        warning = ""

    return PitchDurationCheck(
        word_count=word_count,
        target_seconds=safe_target,
        estimated_seconds=estimated_seconds,
        wpm=safe_wpm,
        is_too_long=too_long,
        is_too_short=too_short,
        can_save=True,
        warning_message=warning,
    )
