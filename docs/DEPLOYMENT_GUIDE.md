# Deployment & Vercel Configuration Guide

This guide details how to deploy the **AI Campus Placement Agent** to Vercel and other cloud environments, lists all required settings and environment variables, explains the root cause investigation for serverless function errors, and documents how to run lightweight pre-flight deployment checks.

---

## 1. Vercel Architecture Overview

The AI Campus Placement Agent is a Python Flask WSGI application configured to run seamlessly as a Serverless Function on Vercel:

- **WSGI Entrypoint (`api/index.py`)**: Exposes the Flask application instance (`app`) to Vercel's Python Serverless Runtime.
- **Routing Configuration (`vercel.json`)**: Declares `api/index.py` as a Python serverless function and uses a catch-all route to forward incoming HTTP requests to it. This preserves the original request path for Flask route matching; a generic rewrite would expose `/api/index.py` to Flask and cause every request to be treated as an unauthenticated API call.
- **Serverless Ephemeral Storage**: When deployed on Vercel (`VERCEL=1`), the default paths for SQLite, file uploads, PDF reports, and backups point to `/tmp`. Each function instance has its own scratch space, so these files can disappear between invocations and cannot serve as a shared production datastore.
- **Cold-Start & Warm-Up Monitoring (Issue #788)**:
  - In serverless environments, inactive functions scale to zero. When a new request arrives, a cold start occurs while the runtime initializes Python, imports dependencies, and connects to the database, which can take several seconds.
  - The application provides a lightweight warm-up endpoint: `/api/warmup` (also aliased under `/api/v1/warmup`).
  - Warm-up requests measure initialization duration, verify basic database readiness without heavy migrations, and record invocation lifecycle metrics.
  - `vercel.json` includes automated cron scheduling (`*/5 * * * *`) targeting `/api/warmup` to keep serverless containers primed during peak campus placement hours.
  - Diagnostics on container uptime and cold starts are available at `/api/diagnostics/coldstart`.


### Durable SQLite & Production PostgreSQL Persistence (Issue #786)

In serverless environments such as Vercel, the default filesystem (`/tmp`) is ephemeral and resets across container lifecycles or new deployments. To make data persistent in production, the application supports two approaches using the same codebase:

1. **Persistent Serverless Database (PostgreSQL via Neon, Supabase, or AWS RDS)**:
   - Configure `DATABASE_URL` or `POSTGRES_URL` in your Vercel Project Settings > Environment Variables.
   - Example connection string: `postgresql://user:password@ep-cool-project.us-east-2.aws.neon.tech/neondb?sslmode=require`
   - The application automatically detects `DATABASE_URL` via `utils.persistent_db`, translates parameter placeholders (`?` -> `%s`), wraps result rows to provide dictionary-like attribute and key lookups, and routes transactions seamlessly.
   - Local development continues using SQLite with zero configuration required.

2. **Durable SQLite Deployments (VPS / Container Volume)**:
   - Run one application replica with one WSGI worker on a single host with a persistent local filesystem. Serve `app:app` through the host's production WSGI server. Put the database on a writable volume and set `DATABASE_PATH` to the file on that volume. Keep the database and its `-wal` and `-shm` sidecars in the same writable directory. For a container deployment, replace the Compose example's single-file database bind mount with a directory mount. Keep the existing upload and report mounts if you use those features.

In the `web` service, the database portion of that configuration can look like this.

```yaml
environment:
  - DATABASE_PATH=/var/lib/placement/placement_agent.db
volumes:
  - ./placement-data:/var/lib/placement
```

Create `placement-data` first and grant the application process write access. Confirm the effective mount and environment with `docker compose config`. Vercel's filesystem is useful for disposable previews. For a scaled service with multiple replicas or serverless functions, configure `DATABASE_URL` or `POSTGRES_URL` to connect to managed PostgreSQL.

#### Persistent Serverless Database vs Local SQLite Architecture

| Feature | Local Development (SQLite) | Serverless Production (PostgreSQL) |
|---|---|---|
| **Driver / Engine** | `sqlite3` with WAL mode | `psycopg2` / `psycopg` via `utils.persistent_db` |
| **Config Variable** | `DATABASE_PATH` (defaults to local `.db`) | `DATABASE_URL` or `POSTGRES_URL` |
| **Storage Durability** | Stored on local disk | Stored on persistent cloud PostgreSQL (Neon / Supabase / RDS) |
| **Concurrency Model** | Single writer with WAL reader concurrency | Native multi-connection relational concurrency |
| **Application Layer** | Same SQL queries, row access, transactions (`db.connection`) | Same SQL queries, row access, transactions (`db.connection`) |

#### Concurrent access and backups

- The application opens SQLite connections in WAL mode with `busy_timeout=5000` (five seconds). Readers can continue while a writer is active, and SQLite serializes writers. Keep write transactions short. If lock errors persist, inspect long transactions and worker count before raising the timeout. See [SQLite WAL concurrency](https://sqlite.org/wal.html#concurrency).
- Create a new snapshot using the app's admin backup operation or `db.system.create_database_backup()`. Both use SQLite's online backup API so committed WAL data is included. Copy the completed backup to protected storage outside the application host. Copying just the live `.db` file can miss committed transactions that still reside in the WAL. See the [SQLite Online Backup API](https://sqlite.org/backup.html).
- To restore, pause application traffic and stop all writers. Keep a fresh safety snapshot and validate the selected backup with `utils.backup_restoration.validate_backup_file()`. Run `restore_database_from_backup()` with the deployment's `DATABASE_PATH` from a maintenance process using the same storage. It validates the replacement and records a safety snapshot. Confirm the integrity check and expected data after restoration, then restart traffic.

For a disposable local verification, run `python -m pytest tests/test_database_backup.py tests/test_backup_restoration.py tests/test_deployment.py` from the repository root. Rehearse a restore against a temporary copy before scheduling a production recovery.

---

## 2. Root Cause Investigation & Fixes (Vercel 500 FUNCTION_INVOCATION_FAILED)

### What Happened
During deployment review, the live site returned HTTP 500 `FUNCTION_INVOCATION_FAILED`. In Vercel serverless functions, this status code indicates that the Python runtime crashed upon function invocation before returning an HTTP response.

### Root Cause Analysis
1. **Missing Typing Import (`utils/database.py`)**:
   - Function type annotations in `utils/database.py` referenced `Union[...]`, but `Union` was omitted from `from typing import Optional, List, Dict, Any`.
   - Because `app.py` imports `utils.database` at module load time, the unhandled `NameError: name 'Union' is not defined` crashed the process immediately on import.
2. **Missing CSRF Module Imports (`app.py`)**:
   - During merge resolution of structured logging (#301), the import statement `from utils.csrf import csrf, CSRFError, generate_csrf` was inadvertently wiped from `app.py`.
   - When the WSGI app initialized, line 288 (`csrf.init_app(app)`) raised `NameError: name 'csrf' is not defined`, crashing the serverless container.
3. **Incomplete Public Endpoints Set (`app.py`)**:
   - Several public endpoints (`privacy_policy`, `forgot_password`, `reset_password`, `get_company_profile`) were missing from `public_endpoints` in `require_login()`, causing unauthenticated visitors to trigger unwanted 302 redirects or 401 errors.
4. **Strict Secret Key Requirement Fallback (`config.py`)**:
   - If `FLASK_ENV=production` was configured without setting `FLASK_SECRET_KEY`, `config.py` threw an unhandled `RuntimeError`, killing the function.
5. **Missing Vercel Serverless Entrypoint & Config**:
   - Without the explicit `vercel.json` Python build/route and `api/index.py`, Vercel could not reliably map incoming web traffic to the Flask application.

### Solutions Applied
- Added `Union` to imports in `utils/database.py`.
- Restored `from utils.csrf import csrf, CSRFError, generate_csrf` in `app.py`.
- Added missing public routes (`"privacy_policy"`, `"forgot_password"`, `"reset_password"`, `"get_company_profile"`) to `public_endpoints` in `app.py`.
- Updated `config.py` with multi-OS temporary storage fallbacks and safe serverless secret key handling with clear warnings.
- Created `api/index.py` and `vercel.json` for proper Vercel routing.
- Created `utils/deployment_check.py` and `tests/test_deployment.py` to prevent future regressions.

---

## 3. Required & Recommended Environment Settings

Configure these variables in your **Vercel Project Settings > Environment Variables** (or in your `.env` file for local development):

| Variable Name | Required? | Default Value | Description |
|---|---|---|---|
| `FLASK_SECRET_KEY` | **Required (Prod)** | `dev-secret-key-12345` | Cryptographic key used to sign session cookies and CSRF tokens. Must be a long random string in production. |
| `DATABASE_URL` / `POSTGRES_URL` | **Recommended (Vercel Prod)** | `""` | Persistent PostgreSQL connection URI (e.g. Neon, Supabase, Vercel Postgres). When unset on Vercel, defaults to ephemeral SQLite in `/tmp`. |
| `GEMINI_API_KEY` | **Required (if `LLM_PROVIDER=gemini`)** | `""` | Google Gemini API key used for resume evaluation, ATS scoring, and interview generation. |
| `LLM_PROVIDER` | Optional | `gemini` | Active LLM backend (`gemini`, `openai_compatible` / `openai` / `ollama`, or `fake`). See [LLM Providers Guide](LLM_PROVIDERS.md). |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL` | Optional | `""` / `https://api.openai.com/v1` / `gpt-4o-mini` | Configuration for OpenAI-compatible HTTP and local model servers (e.g., Ollama, vLLM). |
| `ADMIN_SECRET_KEY` | Optional | `admin-default-secret-key-2026` | Key required for accessing administrative backup and migration endpoints. |
| `FLASK_ENV` | Optional | `production` | Set to `production` on live deployments; enables secure cookie attributes (`Secure`, `HttpOnly`, `SameSite=Lax`). |
| `RATE_LIMIT_ENABLED` | Optional | `true` | Enables in-memory endpoint rate limiting to prevent abuse. |
| `RATE_LIMIT_ANALYZE` | Optional | `5/hour` | Quota limit for computationally expensive resume analysis calls. |
| `MAX_UPLOAD_SIZE_MB` | Optional | `5` | Maximum allowed file size for resume uploads in megabytes. |
| `LOG_LEVEL` | Optional | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |
| `SESSION_TIMEOUT_MINUTES` | Optional | `30` | Inactivity duration in minutes before user session automatically expires. |
| `CAPTCHA_PROVIDER` | Optional | `""` | Privacy-friendly CAPTCHA provider (`turnstile` or `hcaptcha`). Disabled when unset. |
| `CAPTCHA_SITE_KEY` | Optional | `""` | Public site key for Turnstile or hCaptcha widget rendering. |
| `CAPTCHA_SECRET_KEY` | Optional | `""` | Secret server key for backend token verification. |
| `CAPTCHA_FAIL_OPEN` | Optional | `false` | Whether to allow requests to proceed if the CAPTCHA verification service is unreachable. |
| `KEEP_UPLOAD_FILES` | Optional | `false` | Keep uploaded resume files (PDF/DOCX) on disk for debugging. Only honored in development/test mode (#922). |
| `RESUME_ENCRYPTION_ENABLED` | Optional | `false` | Enables AES-128-CBC/Fernet encryption at rest for stored resume texts in analyses and resume library (#922). |
| `RESUME_TEXT_ENCRYPTION_KEY` | Optional | `""` | Primary encryption key (Fernet URL-safe base64 or passphrase derived with SHA-256) (#922). |
| `RESUME_TEXT_FALLBACK_KEYS` | Optional | `""` | Comma-separated previous encryption keys to support zero-downtime key rotation (#922). |


---

## 4. How to Deploy to Vercel

### Option A: Via GitHub Integration (Recommended)
1. Push your repository to GitHub.
2. Go to the [Vercel Dashboard](https://vercel.com/dashboard) and click **"Add New..." > "Project"**.
3. Select your GitHub repository.
4. Under **Environment Variables**, add:
   - `FLASK_SECRET_KEY`: `<your-random-secret-key>`
   - `GEMINI_API_KEY`: `<your-google-gemini-api-key>`
5. Leave Build & Output Settings as default (Vercel automatically detects `vercel.json` and `requirements.txt`).
6. Click **Deploy**.

### Option B: Via Vercel CLI
```bash
# Install Vercel CLI globally
npm install -g vercel

# Link and deploy to production
vercel --prod
```

### Option C: Production WSGI Server (Gunicorn & Docker)

For standalone Linux hosts, virtual machines, or containerized environments, the application includes a dedicated production WSGI entrypoint (`wsgi.py`) and Gunicorn configuration (`gunicorn.conf.py`):

```bash
# Direct execution with Gunicorn configuration
gunicorn --config gunicorn.conf.py wsgi:app

# Or containerized deployment with Docker
docker compose up -d --build
```

**Production Security & Operational Guarantees:**
- **Debug Mode Strictly Disabled**: `wsgi.py` and `gunicorn.conf.py` enforce `DEBUG=False` and `FLASK_DEBUG=0`.
- **Fail-Closed Production Policy**: When `APP_ENV=production`, `FLASK_ENV=production`, or `VERCEL=1`, the application rejects any attempt to enable Flask debug mode (overriding any CLI `--debug` flags or `FLASK_DEBUG=1` variables).
- **Concurrency & Resource Management**: Worker processes are dynamically calculated from CPU cores (`max(2, min(8, (cpu_count * 2) + 1))`), configurable via `WEB_CONCURRENCY` or `GUNICORN_WORKERS`.
- **Safe Development Binding**: When debug mode is active during local development (`python app.py --debug`), host binding is restricted to `127.0.0.1` to prevent exposing the interactive debugger over external networks.

---

## 5. Lightweight Pre-Flight Deployment Check

To prevent broken releases from ever reaching production, a lightweight pre-flight deployment check is included:

### Running the Check Locally
```bash
python utils/deployment_check.py
```

Expected output:
```text
======================================================================
  AI Campus Placement Agent - Deployment Pre-Flight Smoke Check
======================================================================
[PASS] Configuration Files: vercel.json, api/index.py, requirements.txt verified.
[PASS] App WSGI Initialization: Module imports clean without runtime NameErrors.

--- Public Routes Probe ---
  [PASS] /                      200    59.3ms - Home landing page
  [PASS] /healthz               200    10.3ms - Health probe / readiness endpoint
  [PASS] /health                200    10.5ms - Health alias endpoint
  [PASS] /api/health            200    11.0ms - API health check
  [PASS] /login                 200    16.4ms - Authentication login page
  [PASS] /register              200    10.9ms - Student registration page
  [PASS] /privacy               200     8.5ms - Privacy policy page
  [PASS] /forgot-password       200    11.1ms - Password recovery page
  [PASS] /api/company/Google    200    10.0ms - Company hiring guide profile API
======================================================================
  RESULT: DEPLOYMENT CHECK PASSED (Release ready for Vercel)
======================================================================
```

### Automatic Database Migration Verification (Issue #789)

To ensure that deployments never expose users to mismatched or out-of-date tables, run the deployment migration verification step:

```bash
python utils/migration_verifier.py
```

- **Pre-flight & Post-deployment**: Verifies all disk migrations against `schema_migrations` and confirms essential core tables (`users`, `analyses`, `jobs`, `applications`) exist.
- **Automated Verification API**: Query `GET /api/admin/migrations/verify?secret=<ADMIN_SECRET_KEY>` to verify schema health remotely. Returns `200 OK` on full compatibility or `409 Conflict` if migrations are pending.
- **Integrated in Pre-flight Check**: `python utils/deployment_check.py` automatically validates database migrations alongside configuration and public routes.

### Running via Pytest
```bash
pytest tests/test_deployment.py -v --no-cov
```

### CI/CD Integration
The check is automatically run as part of the GitHub Actions CI workflow (`.github/workflows/ci.yml`) under the `environment-diagnostics` job before tests or builds proceed.


### Production session secret

Vercel deployments (including previews) and other hosts with `FLASK_ENV=production`
fail startup if the session secret is missing, shorter than 32 UTF-8 bytes, a
repeated single character, or a recognizable example placeholder. These checks
reject obvious mistakes; they do not measure a key's entropy. Generate a random
key with `python -c "import secrets; print(secrets.token_hex(32))"`, then configure
`FLASK_SECRET_KEY` in the host's secret settings and redeploy. Never commit or log
the value.

The legacy `SECRET_KEY` environment name remains supported when
`FLASK_SECRET_KEY` is unset; an explicitly configured canonical key takes
precedence and must itself pass validation. `DEFAULT_SECRET_KEY` is a local
development fallback only and cannot satisfy production configuration. Set
`FLASK_ENV=production` explicitly on non-Vercel production hosts. Local
development retains its existing fallback.

Keep the configured key stable across instances and restarts. Changing it
invalidates existing signed sessions, so plan a key change as a session reset.

---

## 6. Resume Privacy, File Cleanup & Text Encryption (#922)

### Automatic Upload File Cleanup
To minimize document retention and protect sensitive candidate data:
- Uploaded PDF and DOCX files are deleted from the server immediately after text extraction finishes.
- Cleanup occurs on both successful extractions and on failure/error paths (e.g. invalid file, corrupted PDF, password protection, scanning error, or unexpected exception).
- **Development Debugging**: To retain uploaded files on disk during development or testing, set `KEEP_UPLOAD_FILES=true` in your `.env`. This option is strictly ignored in `production` environments to avoid leaking sensitive files.

### Stored Resume Text Encryption at Rest
Resume text stored in the database (`analyses` and `student_resumes` tables) can be encrypted at rest using Fernet symmetric encryption (`AES-128-CBC` with `HMAC-SHA256`).

- **Disabled by default**: For backwards compatibility with existing installations, encryption is disabled by default (`RESUME_ENCRYPTION_ENABLED=false`). Existing plaintexts remain readable without alteration.
- **Prefix Isolation**: Encrypted values are stored with the prefix `enc::v1::`. When retrieving records, unencrypted legacy entries are returned as-is, ensuring zero downtime or corruption during upgrades.

### Enabling Encryption
1. Generate a 32-byte URL-safe base64 Fernet key:
   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
2. Configure the following variables in `.env` or Vercel:
   ```bash
   RESUME_ENCRYPTION_ENABLED=true
   RESUME_TEXT_ENCRYPTION_KEY=<generated-key>
   ```

### Key Rotation Procedure
To rotate the encryption key without disrupting access to previously encrypted resume records:
1. Generate a new key for `RESUME_TEXT_ENCRYPTION_KEY`.
2. Move the previous active key into `RESUME_TEXT_FALLBACK_KEYS`. If multiple keys have been retired, list them separated by commas:
   ```bash
   RESUME_TEXT_ENCRYPTION_KEY=<new-primary-key>
   RESUME_TEXT_FALLBACK_KEYS=<old-key-1>,<old-key-2>
   ```
3. Deploy the application with the updated configuration.
4. **How decryption works during rotation**: The application attempts decryption with the primary key first. If decryption fails, it sequentially tries each key in `RESUME_TEXT_FALLBACK_KEYS`.
5. Any newly analyzed or updated resume will automatically be encrypted using the new primary key.

---

## 7. Multi-Worker PostgreSQL Deployment & Docker Compose Example (#927)

For campus deployments serving multiple Gunicorn workers or high concurrent traffic, switch from single-writer local SQLite to PostgreSQL by setting `DATABASE_URL` (no application code changes required).

### Environment Settings

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `""` (unset) | Primary connection URI (`postgresql://user:password@host:5432/dbname` or `sqlite:///path/to/db.sqlite`). When unset, local SQLite (`DATABASE_PATH`) is used exactly as before. |
| `POSTGRES_URL` | `""` (unset) | Alternate PostgreSQL connection URI fallback checked if `DATABASE_URL` is unset. |
| `WEB_CONCURRENCY` | auto | Number of Gunicorn workers (safe to scale above `1` once `DATABASE_URL` points to PostgreSQL). |

If `DATABASE_URL` points to PostgreSQL and the database is unreachable, credentials fail, or the driver (`psycopg2` / `psycopg`) is missing, `db.connection.create_connection()` raises `DatabaseConnectionError` (with sanitized credentials) rather than silently falling back to an empty local SQLite file. Invalid URL schemes raise `DatabaseConfigurationError`.

### Schema Creation & Migrations

Migrations in `db/migrations.py` (`init_db()` / `run_migrations()`) and `utils/migrations.py` run cleanly on both SQLite and PostgreSQL:
- DDL statements automatically convert SQLite idioms (`INTEGER PRIMARY KEY AUTOINCREMENT`, `COLLATE NOCASE`, `DATETIME`, `BLOB`) into PostgreSQL equivalents (`SERIAL PRIMARY KEY`, `TIMESTAMP`, `BYTEA`).
- Column and table introspection uses `db.connection.get_table_columns()` and `db.connection.table_exists()` instead of SQLite-only `PRAGMA` or `sqlite_master` queries.

### Docker Compose Example (`docker-compose.postgres.yml`)

The repository includes [docker-compose.postgres.yml](../docker-compose.postgres.yml) for running a multi-worker Gunicorn container backed by PostgreSQL 16:

```yaml
version: '3.8'

services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: placement_agent
      POSTGRES_USER: placement
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-placement_dev_password}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U placement -d placement_agent"]
      interval: 10s
      timeout: 5s
      retries: 5

  web:
    build: .
    depends_on:
      postgres:
        condition: service_healthy
    ports:
      - "5000:5000"
    environment:
      - APP_ENV=production
      - FLASK_ENV=production
      - FLASK_DEBUG=0
      - FLASK_SECRET_KEY=${FLASK_SECRET_KEY}
      - GEMINI_API_KEY=${GEMINI_API_KEY}
      - DATABASE_URL=postgresql://placement:${POSTGRES_PASSWORD:-placement_dev_password}@postgres:5432/placement_agent
      - WEB_CONCURRENCY=4
    volumes:
      - ./uploads:/app/uploads
      - ./reports:/app/reports

volumes:
  postgres_data:
```

Start the stack with:

```bash
export FLASK_SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
export GEMINI_API_KEY=your_gemini_api_key
docker compose -f docker-compose.postgres.yml up -d --build
```


