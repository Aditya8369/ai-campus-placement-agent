"""Auditor for standalone Flask blueprints and registration status."""

from __future__ import annotations

from typing import Dict, Iterable, List


def audit_blueprint_registration(
    blueprint_files: Iterable[str],
    registered_blueprints: Iterable[str],
) -> Dict[str, List[str]]:
    """Compare blueprint modules against registered blueprint names."""
    reg_set = {str(r).strip() for r in (registered_blueprints or []) if str(r).strip()}
    registered: List[str] = []
    unregistered: List[str] = []
    for bp in sorted({str(b).strip() for b in (blueprint_files or []) if str(b).strip()}):
        if bp in reg_set:
            registered.append(bp)
        else:
            unregistered.append(bp)
    return {"registered": registered, "unregistered": unregistered}
