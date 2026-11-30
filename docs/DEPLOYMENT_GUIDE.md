# Deployment & Vercel Configuration Guide

This guide details how to deploy the **AI Campus Placement Agent** to Vercel and other cloud environments, lists all required settings and environment variables, explains the root cause investigation for serverless function errors, and documents how to run lightweight pre-flight deployment checks.

---

## 1. Vercel Architecture Overview

The AI Campus Placement Agent is a Python Flask WSGI application configured to run seamlessly as a Serverless Function on Vercel:

- **WSGI Entrypoint (`api/index.py`)**: Exposes the Flask application instance (`app`) to Vercel's Python Serverless Runtime.
- **Routing Configuration (`vercel.json`)**: Declares `api/index.py` as a Python serverless function and uses a catch-all route to forward incoming HTTP requests to it. This preserves the original request path for Flask route matching; a generic rewrite would expose `/api/index.py` to Flask and cause every request to be treated as an unauthenticated API call.
- **Serverless Ephemeral Storage**: When deployed on Vercel (`VERCEL=1`), the default paths for SQLite, file uploads, PDF reports, and backups point to `/tmp`. Each function instance has its own scratch space, so these files can disappear between invocations and cannot serve as a shared production datastore.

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
| `GEMINI_API_KEY` | **Required (AI)** | `""` | Google Gemini API key used for resume evaluation, ATS scoring, and interview generation. |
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
