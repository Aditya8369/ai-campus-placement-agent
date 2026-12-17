"""Motion and auto-advance pause state helpers for accessibility.

Respects `prefers-reduced-motion` and provides a user-togglable pause state
for any nonessential animated or auto-advancing UI content.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class MotionPlaybackState:
    """Tracks whether auto-advancing or animated content should play or pause."""

    prefers_reduced_motion: bool = False
    user_paused: bool = False

    @property
    def is_playing(self) -> bool:
        """Return True only when neither reduced-motion nor user-pause is active."""
        return not self.prefers_reduced_motion and not self.user_paused

    def toggle_pause(self) -> bool:
        """Toggle user pause state and return the new `is_playing` value."""
        self.user_paused = not self.user_paused
        return self.is_playing

    def to_dict(self) -> Dict[str, Any]:
        """Serialize playback state and accessible button label."""
        return {
            "prefers_reduced_motion": self.prefers_reduced_motion,
            "user_paused": self.user_paused,
            "is_playing": self.is_playing,
            "toggle_label": "Resume animations" if not self.is_playing else "Pause animations",
        }
