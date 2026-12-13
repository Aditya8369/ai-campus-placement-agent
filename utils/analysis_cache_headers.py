"""
Personal Analysis Page Cache Headers (utils/analysis_cache_headers.py)
======================================================================
Applies `Cache-Control: no-store, no-cache, must-revalidate, private, max-age=0`,
`Pragma: no-cache`, and `Expires: 0` on pages and API responses that display
personal analysis data so shared browsers or proxies cannot cache them (#1582).
"""

from typing import Any

PERSONAL_ANALYSIS_PATHS = (
    "/analysis",
    "/history",
    "/results",
    "/reports",
    "/dashboard",
    "/api/analysis",
)


def requires_private_no_store(path: str) -> bool:
    low = (path or "").lower()
    return any(low.startswith(prefix) for prefix in PERSONAL_ANALYSIS_PATHS)


def set_personal_analysis_cache_headers(response: Any, path: str = "") -> Any:
    if not path or requires_private_no_store(path):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response
