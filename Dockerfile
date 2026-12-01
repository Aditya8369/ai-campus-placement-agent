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
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ==============================================================================
# Stage 2: Runtime — small base image, non-root user, runtime-only secrets
# ==============================================================================
FROM python:3.11-slim AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_APP=app.py \
    FLASK_DEBUG=0 \
    PORT=5000

# Create a dedicated non-root user and group
RUN groupadd --system --gid 1001 appgroup && \
    useradd --system --uid 1001 --gid appgroup --create-home appuser

# Copy pre-built Python packages from builder
COPY --from=builder /install /usr/local

# Copy application source (secrets excluded via .dockerignore)
COPY --chown=appuser:appgroup . .

# Ensure writable runtime directories for non-root user
RUN mkdir -p /app/uploads /app/reports /app/instance && \
    chown -R appuser:appgroup /app/uploads /app/reports /app/instance

USER appuser

EXPOSE 5000

# Container health check against the dedicated /healthz endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '5000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/healthz', timeout=5)" || exit 1

# Bind to 0.0.0.0 and honor runtime PORT (never bake secrets into image)
CMD ["sh", "-c", "exec python -m flask --app app:app run --host=0.0.0.0 --port=${PORT:-5000} --no-debugger --no-reload"]
