"""
CSRF Protection Route Auditor (utils/csrf_route_auditor.py)
===========================================================
Audits Flask state-changing routes (POST, PUT, PATCH, DELETE) to verify
whether CSRF protection is enforced and flags any route that bypasses CSRF
without being in an explicit allowlist (#1578).
"""

from typing import Any, Dict, List, Optional, Set

STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def audit_csrf_protection(
    app: Any,
    explicit_exempt_endpoints: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    exempt_allowlist = explicit_exempt_endpoints or set()
    protected: List[str] = []
    unprotected: List[str] = []

    for rule in app.url_map.iter_rules():
        methods = set(rule.methods or set()) & STATE_CHANGING_METHODS
        if not methods:
            continue
        endpoint = rule.endpoint
        view_fn = app.view_functions.get(endpoint)
        is_exempt = bool(getattr(view_fn, "_csrf_exempt", False))
        if is_exempt and endpoint not in exempt_allowlist:
            unprotected.append(f"{endpoint} ({', '.join(sorted(methods))})")
        else:
            protected.append(endpoint)

    return {
        "all_protected": len(unprotected) == 0,
        "protected_count": len(protected),
        "unprotected_routes": unprotected,
    }
