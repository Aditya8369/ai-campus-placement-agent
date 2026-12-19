# Serverless Platforms & Vercel Preview Guide

This guide explains what works on ephemeral serverless platforms (such as **Vercel** deployments and PR preview environments), what does **not** persist without an external database, how writable paths default to temporary storage, and what setup to use in production.

---

## 1. Compatibility Matrix: What Works vs. What Does Not

| Feature / Capability | Serverless without `DATABASE_URL` (Preview Mode) | Serverless + Managed PostgreSQL (`DATABASE_URL`) | Persistent Host (Docker / VM / Render) |
|---|---|---|---|
| Public pages, demo mode (`/demo`), calculators, checklists, company directory | **Works** | **Works** | **Works** |
| Rule-based ATS check, skill gap match, JD scam checker, timeline/contact audits | **Works** | **Works** | **Works** |
| Short Gemini calls finishing within function timeout (`GEMINI_REQUEST_TIMEOUT` <= platform limit) | **Works** | **Works** | **Works** |
| User accounts, saved analyses, tracker items, interview history across cold starts | **Ephemeral only** (instance `/tmp` resets on recycle) | **Works** (stored in PostgreSQL) | **Works** |
| Uploaded files (`uploads/`) & generated PDFs (`reports/`) persisting across requests | **Does not persist** (per-instance scratch `/tmp`) | **Does not persist** (download immediately; local disk is ephemeral) | **Works** (persists on disk / mounted volume) |
| Async background jobs running > 10–60s after HTTP response (`ThreadPoolExecutor`) | **Limited** (platform may freeze/kill worker after response) | **Limited** (subject to platform execution ceiling) | **Works** |
| Local SQLite backups & file retention cleanup across instances | **Not shared / ephemeral** | **Use managed DB backups** | **Works** |
| Local Ollama models (`LLM_PROVIDER=ollama` on localhost) | **Does not work** | **Does not work** (use hosted API) | **Works** |

---

## 2. Writable Paths & Temporary Directory Defaults

Because serverless runtimes mount the repository directory read-only, `config.py` resolves writable storage paths via `resolve_writable_paths()`:

- **Serverless auto-detection**: Activated automatically when `VERCEL=1`, `AWS_LAMBDA_FUNCTION_NAME`, `NETLIFY`, or `SERVERLESS=true` is set (or if creating directories under the project root raises `PermissionError` / `OSError`).
- **Default serverless paths**: Uses the system temporary directory (`tempfile.gettempdir()`, `/tmp` on Linux Vercel functions) for:
  - `UPLOAD_FOLDER` (`<temp>/uploads`)
  - `REPORT_FOLDER` (`<temp>/reports`)
  - `BACKUP_DIR` (`<temp>/backups`)
  - `DATABASE_PATH` (`<temp>/placement_agent.db`)
- **Explicit configuration overrides**: Every writable path can be overridden individually via environment variables:
  - `STORAGE_DIR`
  - `UPLOAD_FOLDER`
  - `REPORT_FOLDER`
  - `BACKUP_DIR`
  - `DATABASE_PATH`

---

## 3. Ephemeral Persistence Notice & Preview Mode Behavior

When `utils.persistent_db.get_persistence_status()` detects a serverless environment (`is_serverless=True`) without a persistent database (`DATABASE_URL`, `POSTGRES_URL`, or `POSTGRES_PRISMA_URL`), the app switches into `ephemeral_sqlite` / `stateless_preview` mode:

- **Visible UI Notice**: Every page displays an **Ephemeral Preview Storage** banner (`templates/_persistence_notice_banner.html`) informing users that data is stored only in temporary scratch space and recommending immediate report download or `/demo` exploration.
- **Health Endpoint Telemetry**: `/health` and `/healthz` report `checks.persistence.mode = "ephemeral_sqlite"` and `status = "ephemeral"` without exposing secrets.

---

## 4. Recommended Production Setup

For durable student accounts, saved analyses, uploads, and background AI analysis jobs, deploy using one of these production architectures:

### Option A: Serverless + External Managed PostgreSQL (Vercel Production)
1. Provision a managed PostgreSQL database (for example **Neon**, **Supabase**, **Vercel Postgres**, or **AWS RDS**).
2. Set `DATABASE_URL` (or `POSTGRES_URL`) in Vercel **Project Settings -> Environment Variables**:
   ```env
   DATABASE_URL=postgresql://user:password@ep-example.us-east-2.aws.neon.tech/neondb?sslmode=require
   FLASK_SECRET_KEY=<at-least-32-random-bytes>
   FLASK_ENV=production
   GEMINI_API_KEY=<your-api-key>
   GEMINI_REQUEST_TIMEOUT=20.0
   ```
3. Set `GEMINI_REQUEST_TIMEOUT` safely below your Vercel function's `maxDuration` so slow calls fail cleanly with a retry message rather than triggering a platform 504 timeout.
4. Keep in mind that files in `UPLOAD_FOLDER` and `REPORT_FOLDER` are still ephemeral on Vercel unless external object storage is added, so students should download PDF/DOCX exports right away.

### Option B: Persistent Host / Container Deployment (Recommended Full-Feature Setup)
Run the app on a persistent Linux VM, VPS, Render Web Service, or Docker host with Gunicorn and mounted volumes (see [Deployment Guide](DEPLOYMENT_GUIDE.md) and `docker-compose.yml`):

```yaml
services:
  web:
    build: .
    environment:
      - FLASK_ENV=production
      - FLASK_SECRET_KEY=${FLASK_SECRET_KEY}
      - GEMINI_API_KEY=${GEMINI_API_KEY}
      - DATABASE_PATH=/var/lib/placement/placement_agent.db
    volumes:
      - ./placement-data:/var/lib/placement
      - ./uploads:/app/uploads
      - ./reports:/app/reports
```

This setup supports durable WAL-mode SQLite (or external PostgreSQL), persistent uploaded/report files, unrestricted background `POST /analyze` worker threads, scheduled retention cleanup, and optional local Ollama models.
