"""Explicit account deletion confirmation validator."""

from __future__ import annotations

from typing import Dict


REQUIRED_CONFIRMATION_PHRASE = "DELETE MY ACCOUNT"


def validate_account_deletion_confirmation(
    typed_phrase: str,
    acknowledged_data_loss: bool,
) -> Dict[str, object]:
    """Verify the user typed the confirmation phrase and acknowledged data loss."""
    if not acknowledged_data_loss:
        return {
            "confirmed": False,
            "error": "Please acknowledge that all saved analyses and history will be permanently removed.",
        }
    if (typed_phrase or "").strip() != REQUIRED_CONFIRMATION_PHRASE:
        return {
            "confirmed": False,
            "error": f"Type '{REQUIRED_CONFIRMATION_PHRASE}' to confirm account deletion.",
        }
    return {"confirmed": True, "error": ""}
