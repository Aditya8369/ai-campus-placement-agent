# Security, Read-Only SQL Sandbox & Input Validation Specification

> **Scope:** Security architecture, threat model, read-only `:memory:` SQLite execution sandbox, client-side XSS escaping rules, CSRF enforcement, and session-scoped persistence isolation across all standalone Flask Blueprints in the **AI Campus Placement Agent**.

---

## 1. Threat Model & Mitigation Matrix

Because the platform accepts raw user text (resumes, offer-letter clauses, Git/Linux commands, SQL `CREATE INDEX` DDL, and `SELECT` queries) and renders dynamic feedback in browser templates, every module enforces defense-in-depth controls across these primary threat vectors:

| Threat Vector | Attack Surface | Primary Mitigation Layers |
| :--- | :--- | :--- |
| **Server-Side Request Forgery (SSRF)** | Job-description URL import (`/api/job-description/extract-url`) | HTTP(S) URLs on ports 80/443 only, rejection of private/non-global DNS answers, IP-pinned connections preserving Host/TLS identity, validation on every redirect, disabled proxies, timeouts, and response-size caps. |
| **Arbitrary SQL / DDL Execution & DoS** | SQL Index Lab (`/sql-index-lab`) & SQL Query Sandboxes | Ephemeral `:memory:` SQLite instances per request, strict regex/keyword allowlisting, `PRAGMA query_only = ON`, `sqlite3.Connection.set_authorizer` callbacks, and `set_progress_handler` CPU step limits (`~500ms` budget). |
| **Stored & Reflected Cross-Site Scripting (XSS)** | Interview Experience Archive, Eligibility Rules, Study Planner, Onboarding Milestones, Quiz & Audit Feedback | Mandatory DOM text encoding (`escapeHtml()` via `document.createElement("div").textContent`) prior to `innerHTML` interpolation; Jinja2 auto-escaping enabled on all `.html` templates. |
| **Cross-Site Request Forgery (CSRF)** | State-mutating `POST`, `PATCH`, and `DELETE` endpoints | Synchronizer token embedded in `<meta name="csrf-token">` and transmitted via `X-CSRFToken` request headers on every `fetch()` mutation. |
| **Cross-Session Data Leakage & IDOR** | User-specific SQLite tables (`company_eligibility_rules`, `weekly_study_blocks`, `onboarding_milestones`) | Server-side `session["user_id"]` resolution (`user-<12-hex>`) and mandatory `WHERE user_id = ?` predicates on every `SELECT`, `UPDATE`, and `DELETE` statement. |

---

## 2. Job-URL Import SSRF Controls

The job-description URL importer in `utils/job_url_extractor.py` accepts only HTTP(S) URLs on ports 80 and 443, resolves each hostname, and rejects every non-global result. Its HTTP transport connects only to those validated IP addresses while retaining the original hostname for the HTTP `Host` header and HTTPS certificate/SNI checks. Proxies and caller-provided session adapters are disabled for the request, and each redirect is resolved and checked before another request is made. Requests also retain bounded connect/read timeouts, redirect count, and response size.

---

## 3. Read-Only `:memory:` SQLite Defense-in-Depth Layers

Interactive SQL labs execute user-supplied SQL against ephemeral, in-memory SQLite connections (`sqlite3.connect(":memory:")`) that are created fresh per API call and closed in a `finally:` block—never touching the application's persistent disk database (`Config.DATABASE_PATH`).

### Layer 1: Ephemeral `:memory:` Connection Isolation
- Every evaluation opens a brand-new `:memory:` SQLite database seeded strictly with synthetic benchmark fixtures.
- Even if a query exhausts memory or throws a runtime error, the connection is destroyed immediately upon request completion (`conn.close()`), preventing cross-user state pollution or disk file corruption.

### Layer 2: Pre-Execution Lexical & Structural Validation
Before any SQL string reaches `conn.execute()`, deterministic validators reject multi-statement smuggling, comments, and unauthorized commands:
- **SQL Index Lab (`utils/sql_index_engine.py`):**
  - Blocks SQL comments (`--`, `/* */`) and rejects `DROP`, `ALTER`, `DELETE`, `INSERT`, `UPDATE`, `REPLACE`, `TRUNCATE`, `ATTACH`, `DETACH`, `PRAGMA`, `VACUUM`, `SELECT`, and `UNION`.
  - Enforces a strict anchor regex matching only `CREATE [UNIQUE] INDEX [IF NOT EXISTS] <index_name> ON <table_name>(<columns>);` (max 3 statements, max 600 characters).
- **Read-Only Query Sandboxes (`SELECT`-Only Mode):**
  - Strips trailing semicolons and rejects any internal `;` character to block stacked queries (`SELECT 1; DROP TABLE users;`).
  - Requires the normalized statement to start with `SELECT` or `WITH` (Common Table Expressions) and rejects mutating keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `ATTACH`, `PRAGMA`, `VACUUM`).

### Layer 3: Engine-Level Read-Only Enforcement (`PRAGMA query_only` & `set_authorizer`)
For read-only query sandboxes, SQLite enforces read-only execution inside the C engine itself:

```python
import sqlite3

READ_ONLY_ALLOWED_ACTIONS = frozenset({
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
})

def _readonly_authorizer(action_code, arg1, arg2, db_name, trigger_name):
    if action_code in READ_ONLY_ALLOWED_ACTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY

def open_sandboxed_readonly_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA query_only = ON;")
    conn.set_authorizer(_readonly_authorizer)
    return conn
