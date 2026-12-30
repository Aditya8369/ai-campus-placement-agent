# REST API Endpoint & JSON Schema Reference

> **Base URL (Local Development):** `http://127.0.0.1:5000`
> **Content-Type:** `application/json; charset=utf-8` (for all JSON API endpoints)
> **Scope:** Complete endpoint contracts, request/response JSON schemas, `curl` examples, error envelopes, and downloadable `.md` / `.csv` / `.json` / `.ics` export routes across all standalone Flask Blueprints in the **AI Campus Placement Agent**.

---

## 1. Standard Envelopes, Headers & Error Handling Conventions

### Request Headers
- **`Content-Type: application/json`** — Required on all `POST` and `PATCH` requests sending JSON bodies.
- **`X-CSRFToken: <token>`** — Required when global CSRF protection is active; read from `<meta name="csrf-token" content="...">` in rendered templates.
- **Session Cookie (`session`)** — Stateful CRUD modules (`study-planner`, `onboarding-roadmap`, `mock-rubric`, `eligibility-checker`) automatically assign and read a signed `user_id` session cookie (`user-<12-hex>`) to scope data per user.

### Standard Success Envelope (`HTTP 200` / `HTTP 201`)
```json
{
  "success": true
}
```

---

## 2. Placement Preparation Progress Tracker (`blueprints/placement_progress.py`)

All tracker routes enforce authenticated student ownership via the signed Flask session (`user_id`). Explicit cross-student `student_id` parameters are rejected with `HTTP 403`. Responses include `Cache-Control: private, no-store, max-age=0`. In demo mode (`is_demo_mode=True` / `user_id="demo_visitor"`), endpoints return synthetic sample data from `utils/demo_mode.py` without querying real student records.

### Endpoints

| Method | Path | Description | Auth / CSRF |
| :--- | :--- | :--- | :--- |
| `GET` | `/placement-progress` | Renders the student Placement Progress dashboard (`templates/placement_progress.html`). | Session (redirects to `/login`) |
| `GET` | `/api/v1/placement-progress/overview` | Full aggregated preparation payload across all modules (`range`, `week`, `category`, `limit`, `offset`). | Session (`401` JSON) |
| `GET` | `/api/v1/placement-progress/history` | Historical module records and activity timeline (`module=all\|resume\|interviews\|coding\|aptitude\|timeline`). | Session (`401` JSON) |
| `GET` | `/api/v1/placement-progress/weekly` | Timezone-aware 7-day activity summary (`week=last_7_days\|current_week\|previous_week`). | Session (`401` JSON) |
| `GET` | `/api/v1/placement-progress/insights` | Normalized dimension breakdown and deterministic, record-traceable insights. | Session (`401` JSON) |
| `POST` | `/api/v1/placement-progress/roadmap/sync` | Syncs dashboard `localStorage` roadmap checklist IDs (`roadmap_tasks_<analysis_id>`) into `roadmap_task_progress`. | Session + `X-CSRFToken` (disabled in demo mode) |

### Authoritative Data Sources

- **Resume Analyses:** `analyses` (`results_json.resume_analysis.ats_score`, fallback `results_json.ats_score`; private resume text and job descriptions excluded).
- **Mock Interviews:** `interviews` joined with `analyses` (plus optional `interview_answers` timestamps; unfinished sessions excluded from score averages; private transcripts excluded).
- **Coding Practice:** `coding_submissions` (`passed` used for distinct solved problems vs. submission pass rate; difficulty matched against existing catalogs, unmatched shown as `Unspecified`; source code excluded).
- **Aptitude & Reasoning:** `aptitude_attempts` (reuses `utils/aptitude_service.get_student_aptitude_summary`).
- **Preparation Roadmap:** `analyses.results_json.learning_roadmap` + `roadmap_task_progress` (migration `026_roadmap_task_progress`), plus optional `roadmap_week_checkpoints` and `student_learning_resource_progress`.
- **Activity Timeline:** Reuses `utils/readiness_timeline_service.get_placement_activity_timeline(..., ensure_table=False)` merged with synced roadmap completions.
- **Weekly Activity:** Derived directly from timestamped source records in the user's IANA timezone (`utils/user_timezone_service.py`) without adding `preparation_activity_log` rows to prevent double-counting.

### Missing-Data Semantics & Overall Readiness Formula

- `null` indicates valid assessment data is unavailable (never coerced to `0`).
- `0` indicates a valid measurement with zero recorded items or activities.
- Default weights: Resume `0.25`, Interviews `0.25`, Coding `0.30` (submission pass rate when `passed` column exists), Aptitude `0.20`.
- Weights are normalized across only the dimensions with valid scores in `[0, 100]`:
  `readiness_score = sum(score_d * (weight_d / sum(available_weights)))`.
- `has_sufficient_data` is `true` when at least 2 dimensions are available. This score is an indicative summary, not a scientifically validated probability of placement.

### Performance & Security

- Every query is parameterized and strictly filtered by `student_id`.
- History queries are bounded (`limit` clamped to `1..200`, default `50`) and avoid N+1 lookups.
- Read paths never execute `CREATE TABLE` DDL and safely degrade when optional tables or columns are absent.
- Rate limited via `utils/rate_limiter.py` (`placement_progress`: 60/min, `placement_progress_sync`: 30/min).

---

## 3. Duplicate Job/Internship Application Detection (`utils/application_duplicate_service.py`)

Checks student-scoped records in `job_applications` before inserting a new application across `POST /applications`, `POST /api/applications`, and `POST /api/internships/saved/<saved_id>/convert`. Never modifies, merges, or deletes existing records and never permanently blocks legitimate separate applications.

### Endpoints

| Method | Path | Behavior | Auth / CSRF |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/applications` | Validates payload, checks duplicates for authenticated student, returns `409` warning with signed `confirmation_token` or `201` on create/confirmed create. | Session (`401`), `403` on mismatched `student_id`, CSRF |
| `POST` | `/applications` | Same server-side duplicate gate; JSON/AJAX requests receive `409` JSON, plain HTML form posts re-render `applications.html` (`409`) with preserved fields and Cancel/Continue Anyway controls. | Session, `403` on mismatched `student_id`, CSRF |
| `POST` | `/api/internships/saved/<saved_id>/convert` | Checks duplicates against `(company_name, title, application_date)` (defaults to today's ISO date) before converting a saved internship into `job_applications`. | Session (`401`), `403` on mismatched `student_id`, CSRF |

### Match Levels & Normalization

- **Company & Role normalization:** NFKC Unicode normalization, trim, lowercase, replace harmless separator punctuation with spaces, collapse repeated spaces. Meaningful distinctions (e.g., `Frontend Developer` vs `Backend Developer`, `C++` vs `C`, `SDE-1` vs `SDE-2`) are preserved.
- **Date normalization:** Parses ISO `YYYY-MM-DD`, ISO timestamps, `DD/MM/YYYY`, `DD Mon YYYY`, etc. into canonical `YYYY-MM-DD`. Missing or invalid dates return `None` and never silently match a known date.
- **`high` (`matched_fields: ["company", "role", "application_date"]`):** Normalized company, role, and valid calendar date all match.
- **`possible` (`matched_fields: ["company", "role"]`):** Normalized company and role match, but at least one date is missing or cannot be reliably compared.
- **Not a duplicate:** Different company, different role, or two valid calendar dates that differ.

### Confirmation Token Flow

- `409` response includes `success: false`, `possible_duplicate: true`, `requires_confirmation: true`, `match_level`, `matched_fields`, sanitized `existing_application` (`id`, `company`, `role`, `application_date`, `status` only), `new_application`, optional `date_comparison_note`, `confirmation_token`, and `message`.
- Resubmit the exact validated payload with `duplicate_confirmation_token` (or `confirmation_token`) to create a separate record. Tokens are HMAC-SHA256 signed with `SECRET_KEY`, time-limited (default 10 minutes), bound to `(student_id, norm_company, norm_role, norm_date)`, and single-use within the worker process to prevent double-submit duplicates.
- Validation and ownership checks always re-run on confirmed requests.

### Testing

- Backend / Security / SQL translation: `.venv/Scripts/python.exe -m pytest --noconftest --no-cov tests/test_application_duplicate_detection.py -v`
- Frontend: `npx vitest run tests/js/unit/application_duplicate_guard.test.mjs`

