"""Public system health page view-model builder (non-sensitive)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict


def build_public_system_health_page(
    app_ok: bool,
    db_ok: bool,
    ai_ok: bool,
) -> Dict[str, Any]:
    """Return non-sensitive component statuses for the public health page."""
    overall = "operational" if (app_ok and db_ok) else "degraded"
    return {
        "overall_status": overall,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "components": [
            {"name": "Web Application", "status": "operational" if app_ok else "unavailable"},
            {"name": "Database", "status": "operational" if db_ok else "unavailable"},
            {"name": "AI Analysis Service", "status": "operational" if ai_ok else "degraded"},
        ],
    }
