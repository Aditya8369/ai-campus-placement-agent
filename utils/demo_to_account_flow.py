"""Demo-to-account conversion helpers preserving selected role/company context."""

from __future__ import annotations

from typing import Dict, Optional
from urllib.parse import urlencode


def build_demo_signup_redirect(
    target_role: Optional[str] = None,
    target_company: Optional[str] = None,
) -> str:
    """Build a /register URL preserving non-sensitive demo goal selections."""
    params: Dict[str, str] = {"from": "demo"}
    if target_role and target_role.strip():
        params["role"] = target_role.strip()
    if target_company and target_company.strip():
        params["company"] = target_company.strip()
    return f"/register?{urlencode(params)}"
