"""Clear account recovery instructions and backup-code guidance."""

from __future__ import annotations

from typing import Dict, List


def get_account_recovery_instructions(has_backup_codes: bool = True) -> Dict[str, object]:
    """Return step-by-step account recovery instructions for students."""
    steps: List[str] = [
        "Enter your registered email address on the Sign In or Reset Password page.",
        "Check your inbox and spam folder for the verification/reset link (valid for 15 minutes).",
    ]
    if has_backup_codes:
        steps.append("If you cannot access your email, use one of your saved single-use recovery codes.")
    else:
        steps.append("If you lost access to your email, contact your campus placement administrator.")
    return {
        "title": "Account Recovery Steps",
        "steps": steps,
        "has_backup_codes": has_backup_codes,
    }
