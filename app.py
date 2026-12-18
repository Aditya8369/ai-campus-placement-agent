"""
Thin application entry point for AI Campus Placement Agent (#553, #2081).
Exports the `create_app` application factory and default `app = create_app()`
instance for WSGI servers, Flask CLI, and backwards-compatible imports.
"""

import logging
import os
import sys

from routes import create_app
from routes.common import (
    APPLICATION_STAGES,
    WALKTHROUGH_STEPS_CATALOG,
    _extract_and_validate_resume,
    _is_student_authorized,
    coordinator_agent,
    extract_text_from_file,
    get_analysis,
    get_available_companies,
    get_db_connection,
    get_resume_review_cache,
    get_valid_password_reset_token,
    live_interview_agent,
    save_resume_review_cache,
)

logger = logging.getLogger(__name__)

app = create_app()


def get_startup_debug_mode() -> bool:
    """
    Safely determines whether Flask debug mode should be enabled during startup (#DisableDebug).

    Fail-closed policy:
    1. In production or serverless environments (APP_ENV=production, FLASK_ENV=production,
       or VERCEL=1), debug mode is strictly forbidden.
    2. Outside production, honors FLASK_DEBUG, '--debug' CLI flag, or explicit development mode.
    """
    app_env = os.getenv("APP_ENV", os.getenv("FLASK_ENV", "")).strip().lower()
    is_prod = app_env == "production" or os.getenv("VERCEL") == "1"

    if is_prod:
        if "--debug" in sys.argv or os.getenv("FLASK_DEBUG", "").strip().lower() in ("1", "true", "yes", "on"):
            logger.warning("Refusing to enable Flask debug mode in production environment.")
        return False

    raw_debug = os.getenv("FLASK_DEBUG", "").strip().lower()
    if raw_debug in ("1", "true", "yes", "on"):
        return True
    if raw_debug in ("0", "false", "no", "off"):
        return False
    if "--debug" in sys.argv:
        return True
    if app_env == "development":
        return True
    return False


__all__ = [
    "app",
    "create_app",
    "get_startup_debug_mode",
    "APPLICATION_STAGES",
    "WALKTHROUGH_STEPS_CATALOG",
    "get_available_companies",
    "coordinator_agent",
    "live_interview_agent",
    "save_resume_review_cache",
    "get_resume_review_cache",
    "_is_student_authorized",
    "_extract_and_validate_resume",
    "get_analysis",
    "get_db_connection",
    "get_valid_password_reset_token",
    "extract_text_from_file",
]


if __name__ == "__main__":
    debug = get_startup_debug_mode()
    port = int(os.getenv("PORT", 5000))
    default_host = "127.0.0.1" if debug else "0.0.0.0"
    host = os.getenv("HOST", default_host)

    if debug:
        print(f" * Starting development server on http://{host}:{port} (Debug: ON)")
    else:
        print(f" * Starting server on http://{host}:{port} (Debug: OFF - Safe Startup)")

    app.run(host=host, port=port, debug=debug)
