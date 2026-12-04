"""
Production Gunicorn WSGI Configuration (#DisableDebug).
======================================================
Configures the production WSGI server for AI Campus Placement Agent:
- Binds to 0.0.0.0:$PORT (default 5000).
- Sets appropriate worker count based on CPU cores.
- Sets request timeout and keepalive.
- Enforces FLASK_DEBUG=0 and APP_ENV=production before server start.
"""

import multiprocessing
import os

# Server socket binding
port = os.getenv("PORT", "5000")
host = os.getenv("HOST", "0.0.0.0")
bind = f"{host}:{port}"
backlog = 2048

# Worker processes
cpu_count = multiprocessing.cpu_count() if hasattr(multiprocessing, "cpu_count") else 2
default_workers = max(2, min(8, (cpu_count * 2) + 1))
workers = int(os.getenv("WEB_CONCURRENCY", os.getenv("GUNICORN_WORKERS", str(default_workers))))
worker_class = "sync"
worker_connections = 1000
timeout = int(os.getenv("GUNICORN_TIMEOUT", "120"))
keepalive = int(os.getenv("GUNICORN_KEEPALIVE", "5"))

# Logging
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info")

# Process naming
proc_name = "ai_campus_placement_agent"


def on_starting(server):
    """Lifecycle hook executed just before master process starts."""
    # Strictly ensure debug mode is disabled for production WSGI server
    os.environ["FLASK_DEBUG"] = "0"
    os.environ["APP_ENV"] = "production"
    if hasattr(server, "log"):
        server.log.info("Starting Gunicorn production WSGI server (Flask Debug: OFF)")
