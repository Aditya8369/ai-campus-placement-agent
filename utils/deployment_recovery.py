"""
Deployment Recovery & Maintenance Page Manager (utils/deployment_recovery.py)
=============================================================================
Provides a fail-safe, self-contained recovery service and route handler that
diagnoses system health, validates connectivity, and renders clear recovery
instructions without crashing when the primary database or services are down (Issue #790).
"""

import os
import uuid
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


def get_recovery_status() -> Dict[str, Any]:
    """
    Collects diagnostic status safely without raising unhandled exceptions:
    - Tests database reachability with a fast timeout.
    - Inspects migration pending count if possible.
    - Checks required environment keys (FLASK_SECRET_KEY, GEMINI_API_KEY).
    - Assembles human-readable headlines and recommendations.
    """
    ref_id = f"REC-{uuid.uuid4().hex[:8].upper()}"
    is_vercel = os.getenv("VERCEL") == "1"
    env_name = "vercel_serverless" if is_vercel else os.getenv("APP_ENV", "production")

    # Check database
    db_ready = False
    pending_migrations = 0
    db_error = None
    try:
        from db.connection import get_connection
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
            db_ready = True
        
        # Check migrations if DB is responsive
        try:
            from utils.migrations import get_migration_status
            mig_stat = get_migration_status()
            pending_migrations = mig_stat.get("pending_count", 0)
        except Exception:
            pending_migrations = 0
    except Exception as e:
        db_ready = False
        db_error = str(e)
        logger.debug(f"Database check failed during recovery status probe: {e}")

    # Check secret keys & AI provider configuration
    flask_secret = os.getenv("FLASK_SECRET_KEY") or os.getenv("SECRET_KEY")
    secret_key_ok = bool(flask_secret and len(flask_secret.strip()) >= 16)
    try:
        from utils.llm.service import is_ai_configured

        ai_configured = is_ai_configured()
    except Exception:
        gemini_key = os.getenv("GEMINI_API_KEY", "")
        ai_configured = bool(gemini_key and len(gemini_key.strip()) > 5)

    overall_healthy = db_ready and (pending_migrations == 0) and secret_key_ok

    if overall_healthy:
        headline = "System Operating Normally"
        message = "All core infrastructure, database connections, and environment parameters are operational."
    elif not db_ready:
        headline = "Database Connectivity Required"
        message = (
            f"The application cannot reach the configured datastore ({db_error or 'Connection failed'}). "
            "Please check DATABASE_URL / POSTGRES_URL environment variables or database host availability."
        )
    elif pending_migrations > 0:
        headline = "Database Schema Migrations Pending"
        message = (
            f"There are {pending_migrations} pending database migration(s) that must be applied "
            "before full application features can be accessed."
        )
    else:
        headline = "Environment Configuration Incomplete"
        message = "Production security parameters or API credentials require configuration."

    return {
        "reference_id": ref_id,
        "environment": env_name,
        "database_ready": db_ready,
        "migrations_pending": pending_migrations,
        "secret_key_ok": secret_key_ok,
        "ai_configured": ai_configured,
        "overall_healthy": overall_healthy,
        "headline": headline,
        "message": message,
        "is_vercel": is_vercel,
    }
