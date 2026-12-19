# ==============================================================================
# Stage 1: Builder — compiles wheels without leaving build tools in final image
# ==============================================================================
FROM python:3.11-slim AS builder

WORKDIR /build

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN grep -viE '^(pytest|hypothesis|flake8|black)\b' requirements.txt > requirements-runtime.txt && \
    pip install --no-cache-dir --no-warn-script-location --prefix=/install -r requirements-runtime.txt && \
    find /install -type d -name "__pycache__" -prune -exec rm -rf {} +

# ==============================================================================
# Stage 2: Runtime — small base image, non-root user, production WSGI + probe
# ==============================================================================
FROM python:3.11-slim AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    FLASK_ENV=production \
    FLASK_DEBUG=0 \
    FLASK_APP=wsgi.py \
    HOST=0.0.0.0 \
    PORT=5000

# Create a dedicated non-root system user and group
RUN groupadd --system --gid 1001 appgroup && \
    useradd --system --uid 1001 --gid appgroup --create-home --shell /usr/sbin/nologin appuser

# Copy pre-built runtime Python packages from builder (no compilers or apt cache)
COPY --from=builder /install /usr/local

# Copy application source (secrets, DBs, uploads, and git history excluded via .dockerignore)
COPY --chown=appuser:appgroup . .

# Ensure writable runtime directories for the non-root user
RUN mkdir -p /app/uploads /app/reports /app/instance /app/backups && \
    chown -R appuser:appgroup /app/uploads /app/reports /app/instance /app/backups

USER appuser

EXPOSE 5000

# Lightweight container health check against the /healthz probe endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import os, sys, urllib.request; port = os.environ.get('PORT', '5000'); resp = urllib.request.urlopen(f'http://127.0.0.1:{port}/healthz', timeout=5); sys.exit(0 if resp.status == 200 else 1)" || exit 1

# Run production Gunicorn WSGI server (binds 0.0.0.0:$PORT, enforces FLASK_DEBUG=0)
CMD ["gunicorn", "--config", "gunicorn.conf.py", "wsgi:app"]
