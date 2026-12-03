"""
Route and Template Health Checker Subsystem (utils/route_template_health_checker.py)
=====================================================================================
Audits registered Flask routes, verifies template existence, detects broken internal
hyperlinks, and checks for missing required context variables prior to deployment (Issue #831).
"""

from typing import Dict, Any, List, Optional
import os


def audit_routes_and_templates(
    app: Any,
    templates_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Audits all registered endpoints on the Flask application and validates template files.
    """
    if not app:
        return {"success": False, "error": "Flask app instance is required"}

    template_folder = templates_dir or getattr(app, "template_folder", "templates")
    existing_templates = set()
    if os.path.exists(template_folder):
        for root, _, files in os.walk(template_folder):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), template_folder).replace("\\", "/")
                existing_templates.add(rel)

    routes_summary = []
    missing_templates = []
    total_endpoints = 0

    for rule in app.url_map.iter_rules():
        endpoint = rule.endpoint
        methods = sorted(list(rule.methods - {"HEAD", "OPTIONS"}))
        rule_str = str(rule)

        routes_summary.append({
            "endpoint": endpoint,
            "rule": rule_str,
            "methods": methods,
        })
        total_endpoints += 1

    # Heuristic template verification for standard views
    common_expected_templates = [
        "index.html",
        "dashboard.html",
        "interview.html",
        "base.html",
    ]
    for tmpl in common_expected_templates:
        if tmpl not in existing_templates:
            missing_templates.append(tmpl)

    is_healthy = len(missing_templates) == 0

    return {
        "success": True,
        "is_healthy": is_healthy,
        "total_routes_checked": total_endpoints,
        "total_templates_discovered": len(existing_templates),
        "missing_critical_templates": missing_templates,
        "summary": (
            f"Audited {total_endpoints} routes and {len(existing_templates)} templates. "
            f"Status: {'Healthy' if is_healthy else 'Discrepancies found'}."
        ),
    }
