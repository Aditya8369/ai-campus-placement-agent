"""Clipboard copy outcome and manual-selection fallback helpers.

Prevents silent failures when browser clipboard permissions are denied or
unsupported, confirming copy only on success and offering a manual-copy
fallback when blocked.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class ClipboardCopyOutcome:
    """Result of attempting to copy text to the user's clipboard."""

    copied: bool
    fallback_required: bool
    status_message: str
    fallback_instruction: str = ""
    selectable_text: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize clipboard outcome for UI state."""
        return {
            "copied": self.copied,
            "fallback_required": self.fallback_required,
            "status_message": self.status_message,
            "fallback_instruction": self.fallback_instruction,
            "selectable_text": self.selectable_text,
        }


def resolve_clipboard_copy_outcome(
    text: str,
    clipboard_succeeded: bool,
    permission_denied: bool = False,
) -> ClipboardCopyOutcome:
    """Return a clear confirmation on success or a manual-selection fallback on failure."""
    if clipboard_succeeded:
        return ClipboardCopyOutcome(
            copied=True,
            fallback_required=False,
            status_message="Copied to clipboard.",
        )

    reason = (
        "Clipboard permission was blocked by your browser."
        if permission_denied
        else "Automatic clipboard copying is unavailable in this browser."
    )
    return ClipboardCopyOutcome(
        copied=False,
        fallback_required=True,
        status_message=reason,
        fallback_instruction="The text has been selected for you — press Ctrl+C (or Cmd+C) to copy manually.",
        selectable_text=text or "",
    )
