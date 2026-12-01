"""
Vercel Cold-Start & Warm-Up Monitoring Utility (utils/coldstart_monitor.py)
==========================================================================
Collects cold-start initialization duration, manages lightweight warm-up
pings, tracks invocation lifecycle metrics, and surfaces serverless health
diagnostics and user-friendly status indicators (Issue #788).
"""

import os
import time
import uuid
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Track process initialization timestamp for cold-start measurement
_PROCESS_START_TIME = time.time()
_INVOCATION_COUNT = 0
_LAST_INVOCATION_TIME = 0.0
_INSTANCE_ID = str(uuid.uuid4())[:8]


def get_instance_id() -> str:
    """Returns the unique identifier for the current serverless container instance."""
    return _INSTANCE_ID


def get_uptime_seconds() -> float:
    """Returns the seconds elapsed since the current process was started."""
    return round(time.time() - _PROCESS_START_TIME, 4)


def record_invocation() -> Dict[str, Any]:
    """
    Records an invocation on the current container instance.
    Determines whether this invocation represents a cold start.
    """
    global _INVOCATION_COUNT, _LAST_INVOCATION_TIME
    now = time.time()
    _INVOCATION_COUNT += 1
    is_cold = (_INVOCATION_COUNT == 1)
    
    idle_seconds = round(now - _LAST_INVOCATION_TIME, 4) if _LAST_INVOCATION_TIME > 0 else 0.0
    _LAST_INVOCATION_TIME = now

    metrics = {
        "instance_id": _INSTANCE_ID,
        "is_cold_start": is_cold,
        "invocation_count": _INVOCATION_COUNT,
        "process_uptime_seconds": get_uptime_seconds(),
        "idle_since_last_call_seconds": idle_seconds,
        "environment": "vercel" if os.getenv("VERCEL") == "1" else "local",
    }
    return metrics


def perform_warmup_check() -> Dict[str, Any]:
    """
    Executes a fast, lightweight warm-up check:
    - Measures runtime container readiness.
    - Tests database reachability (without executing heavy migrations).
    - Returns operational metrics.
    """
    start_time = time.perf_counter()
    invocation_data = record_invocation()
    
    db_status = "ok"
    db_latency_ms = 0.0
    try:
        from db.connection import get_connection
        db_start = time.perf_counter()
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
        db_latency_ms = round((time.perf_counter() - db_start) * 1000, 2)
    except Exception as e:
        logger.warning(f"Warm-up database ping encountered warning: {e}")
        db_status = f"warning: {e}"

    total_duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

    return {
        "status": "ready",
        "instance_id": invocation_data["instance_id"],
        "is_cold_start": invocation_data["is_cold_start"],
        "invocation_count": invocation_data["invocation_count"],
        "process_uptime_seconds": invocation_data["process_uptime_seconds"],
        "warmup_duration_ms": total_duration_ms,
        "database": {
            "status": db_status,
            "latency_ms": db_latency_ms,
        },
        "environment": invocation_data["environment"],
        "message": (
            "Serverless instance warmed up successfully."
            if not invocation_data["is_cold_start"]
            else "Serverless instance cold start completed and ready."
        ),
    }


def get_coldstart_diagnostics() -> Dict[str, Any]:
    """
    Provides administrative diagnostics on instance lifecycle, cold start status,
    and recommended warm-up scheduler configurations.
    """
    return {
        "instance_id": _INSTANCE_ID,
        "invocations_served": _INVOCATION_COUNT,
        "uptime_seconds": get_uptime_seconds(),
        "is_first_invocation_done": _INVOCATION_COUNT > 0,
        "is_vercel": os.getenv("VERCEL") == "1",
        "warmup_endpoint": "/api/warmup",
        "cron_recommendation": {
            "schedule": "*/5 * * * *",
            "target": "/api/warmup",
            "purpose": "Prevents function scale-down to 0 and eliminates cold-start latency for students.",
        },
    }
