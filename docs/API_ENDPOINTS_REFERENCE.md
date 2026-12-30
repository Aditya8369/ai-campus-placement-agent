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

## 3. Company Information Issue Reporting & Maintainer Review (`blueprints/company_reports.py`)

Allows authenticated students to privately report inaccurate, outdated, or broken company information on company guides without ever automatically publishing explanations or modifying `company_profiles`.

### Endpoints

| Method | Path | Description | Auth / CSRF |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/company-reports` | Submits a company issue report (`company_id` or `company_name`, `issue_category`, `explanation`, optional `reference_url`, optional `confirm_duplicate`). Returns `409` non-blocking warning on recent duplicates (24h window) or `201` on persistence. | Session (`401`), `403` on mismatched `student_id`, CSRF, 20/min |
| `GET` | `/api/v1/company-reports/mine` | Lists only the authenticated student's own reports (excludes `maintainer_notes` and `reviewed_by`). | Session (`401`), no-store, 60/min |
| `GET` | `/admin/company-reports` | Protected maintainer review dashboard (`templates/admin_company_reports.html`). | Admin (`403`) |
| `GET` | `/api/v1/admin/company-reports` | Lists filtered reports (`status`, `category`, `company`, `limit`, `offset`) plus aggregate stats. | Admin (`403`), 60/min |
| `GET` | `/api/v1/admin/company-reports/stats` | Returns status counts (`total`, `pending`, `under_review`, `resolved`, `dismissed`). | Admin (`403`), 60/min |
| `GET` | `/api/v1/admin/company-reports/<report_id>` | Returns full report detail with `status_history` audit trail. | Admin (`403`), 60/min |
| `PATCH` | `/api/v1/admin/company-reports/<report_id>/status` | Validates status transitions (`pending`, `under_review`, `resolved`, `dismissed`) and appends audit history. | Admin (`403`), CSRF, 30/min |
| `PATCH` | `/api/v1/admin/company-reports/<report_id>/notes` | Updates private `maintainer_notes` (max 2000 chars). | Admin (`403`), CSRF, 30/min |

### Schema & Migration

- Migration `029_company_information_reports` in `db/migrations.py` creates `company_information_reports` and `company_report_status_history` with explicit rollback helper `rollback_029_company_information_reports`.
- Reports are intentionally decoupled from `company_profile_suggestions` and `company_guide_versions`; maintainers apply verified edits manually through `/admin/companies/versions`.

### Testing

- Backend / Migration / Privacy / Content Safety: `.venv/Scripts/python.exe -m pytest --noconftest --no-cov tests/test_company_reports.py -v`
- Frontend: `npx vitest run tests/js/unit/company_reports.test.mjs`

