"""Docker Compose container hardening check helpers."""

from __future__ import annotations

from typing import Any, Dict, List


def audit_compose_service(name: str, service: Dict[str, Any]) -> List[str]:
    """Return hardening recommendations for a single compose service dict."""
    findings: List[str] = []
    if service.get("privileged") is True:
        findings.append(f"{name}: avoid privileged: true.")
    if not service.get("read_only"):
        findings.append(f"{name}: consider read_only: true where feasible.")
    if not service.get("restart"):
        findings.append(f"{name}: configure an explicit restart policy.")
    return findings
