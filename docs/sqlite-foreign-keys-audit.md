# SQLite Foreign Key Enforcement & `PRAGMA foreign_key_check` Audit (#2063)

SQLite does **not** enforce foreign key constraints unless `PRAGMA foreign_keys = ON` is executed on every database connection. This document records how per-connection enforcement, `ON DELETE CASCADE` / documented alternatives, and existing-database checks are configured across the repository.

---

## 1. Per-Connection Enforcement (`PRAGMA foreign_keys = ON`)

- Central connection helpers in `db/connection.py` (`configure_sqlite_connection`, `enable_sqlite_foreign_keys`, `create_connection`, `get_connection`, `transaction`, `connect_service_db`) execute `PRAGMA foreign_keys = ON` for every SQLite connection.
- Every direct `sqlite3.connect(...)` call across `db/`, `utils/`, and `scripts/` (including read-only URI inspection, `:memory:` connections, backup connections, rate limiter, and standalone service stores) also executes `PRAGMA foreign_keys = ON` immediately upon opening a connection.
- Automated AST regression testing in `tests/test_sqlite_foreign_keys_2063.py` verifies that no module under `app.py`, `db/`, `routes/`, `utils/`, or `scripts/` opens a `sqlite3.connect(...)` connection without enabling `PRAGMA foreign_keys = ON` (directly or via `db.connection`).

---

## 2. Child Table Deletion Policies (`ON DELETE CASCADE` & Documented Alternatives)

### A. Database-Enforced `ON DELETE CASCADE` / `ON DELETE SET NULL`

Migration `023_foreign_key_cascade_enforcement` (`db/migrations.py`) and service DDLs enforce foreign-key cascade behaviour across both fresh and upgraded SQLite databases:

| Child Table | Foreign Key Column | Parent Table (`Column`) | Delete Policy |
| --- | --- | --- | --- |
| `interviews` | `analysis_id` | `analyses (id)` | `ON DELETE CASCADE` |
| `interview_answers` | `session_id` | `interviews (id)` | `ON DELETE CASCADE` |
| `interview_session_state` | `analysis_id` | `analyses (id)` | `ON DELETE CASCADE` |
| `ai_analysis_feedback_reports` | `analysis_id` | `analyses (id)` | `ON DELETE CASCADE` |
| `analysis_cache` | `analysis_id` | `analyses (id)` | `ON DELETE CASCADE` |
| `shared_reports` | `analysis_id` | `analyses (id)` | `ON DELETE CASCADE` |
| `shared_report_views` | `share_id` | `shared_reports (id)` | `ON DELETE CASCADE` |
| `secure_shared_reports` | `analysis_id` | `analyses (id)` | `ON DELETE CASCADE` |
| `job_application_contacts` | `application_id` | `job_applications (id)` | `ON DELETE CASCADE` |
| `application_rounds` | `application_id` | `job_applications (id)` | `ON DELETE CASCADE` |
| `application_round_reflections` | `application_id`, `round_id` | `job_applications (id)`, `application_rounds (id)` | `ON DELETE CASCADE` |
| `job_application_activity_timeline` | `application_id` | `job_applications (id)` | `ON DELETE CASCADE` |
| `peer_group_members` | `group_id` | `peer_accountability_groups (id)` | `ON DELETE CASCADE` |
| `peer_group_goals` | `group_id` | `peer_accountability_groups (id)` | `ON DELETE CASCADE` |
| `peer_group_member_progress` | `goal_id` | `peer_group_goals (id)` | `ON DELETE CASCADE` |
| `announcement_dismissals` | `announcement_id` | `announcements (id)` | `ON DELETE CASCADE` |
| `interview_flashcard_reviews` | `card_id` | `interview_flashcards (id)` | `ON DELETE CASCADE` |
| `referral_contacts` | `application_id` | `job_applications (id)` | `ON DELETE SET NULL` (preserves contact record, clears link) |

### B. Documented Alternatives (Explicit Application-Level Cleanup / Audit Retention)

Some tables intentionally avoid a hard SQLite `FOREIGN KEY` constraint and instead use documented explicit cleanup or retention semantics:

| Table | Reason for Alternative | Handling Mechanism |
| --- | --- | --- |
| `drive_day_checklists` | Standalone drive checklists use `application_id = ''` (`TEXT DEFAULT ''`), which has no parent row in `job_applications`. | `delete_job_application` and `bulk_delete_applications` explicitly delete `WHERE application_id = ? AND student_id = ?`; `delete_user_account_and_personal_data` cascades by `student_id`. |
| `analysis_annotations`, `analysis_section_feedback`, `cohort_benchmarks` | Feature tests and benchmark baselines store synthetic/global labels or analysis IDs independently of user rows. | `delete_analysis` explicitly deletes rows matching `analysis_id`, and `delete_user_account_and_personal_data` cleans user-owned annotations. |
| `application_offer_decision_notes`, `application_stage_history` | Use legacy integer/optional `application_id` columns or standalone company notes not tied 1:1 to `job_applications.id` UUIDs. | Scoped by `user_id` with dedicated delete methods (`OfferDecisionNotesService.delete_offer_notes`, etc.). |
| `interview_experience_helpful_votes` | Helpful votes support arbitrary experience keys without requiring parent lookup on write. | Unique constraint `(experience_id, student_id)` plus `delete_user_account_and_personal_data` cleanup. |
| `announcement_audit_logs` | Immutable admin audit trail; `delete_announcement` writes a `"delete"` audit entry immediately after deleting the `announcements` row. | Append-only audit retention is preserved after parent deletion by design. |
| Student-scoped feature tables (`analyses`, `job_applications`, `extempore_attempts`, `coding_submissions`, etc.) | `student_id` supports pre-registration/default profiles (`default_student`) without requiring a `users` row for local-only workflows. | `db/users.py:delete_user_account_and_personal_data` cascades cleanup across all student tables inside a single transaction. |

---

## 3. Existing Database `PRAGMA foreign_key_check` Audit Results

All 14 SQLite `.db` files present in the workspace (`*.db`, `instance/*.db`, `data/*.db`, `backups/*.db`) were inspected read-only (`?mode=ro`) with `PRAGMA foreign_keys = ON` and `PRAGMA foreign_key_check`:

| Database Path | Tables | Foreign Keys | `PRAGMA foreign_key_check` Violations | Legacy Non-Cascade FKs Found Before Migration `023` |
| --- | ---: | ---: | ---: | --- |
| `placement_agent.db` | 88 | 10 | 0 | `interviews.analysis_id -> analyses (NO ACTION)`, `interview_session_state.analysis_id -> analyses (NO ACTION)` |
| `placement_agent_dev.db` | 44 | 6 | 0 | None |
| `instance/placement_agent.db` | 8 | 1 | 0 | None |
| `instance/rate_limits.db` | 1 | 0 | 0 | None |
| `data/test_debug.db` | 6 | 1 | 0 | `interviews.analysis_id -> analyses (NO ACTION)` |
| `database.db` | 0 | 0 | 0 | None |
| `backups/placement_backup_1794288979.db` | 22 | 1 | 0 | `interviews.analysis_id -> analyses (NO ACTION)` |
| `backups/placement_backup_1794297710.db` | 22 | 1 | 0 | `interviews.analysis_id -> analyses (NO ACTION)` |
| `backups/placement_backup_1795151732.db` | 31 | 2 | 0 | `interviews.analysis_id -> analyses (NO ACTION)` |
| `backups/placement_backup_1795179992.db` | 31 | 2 | 0 | `interviews.analysis_id -> analyses (NO ACTION)` |
| `backups/placement_backup_1795181127.db` | 31 | 2 | 0 | `interviews.analysis_id -> analyses (NO ACTION)` |
| `backups/placement_backup_1795181382.db` | 31 | 2 | 0 | `interviews.analysis_id -> analyses (NO ACTION)` |
| `backups/placement_backup_1795187486.db` | 31 | 2 | 0 | `interviews.analysis_id -> analyses (NO ACTION)` |
| `backups/placement_backup_1795188063.db` | 31 | 2 | 0 | `interviews.analysis_id -> analyses (NO ACTION)` |

**Summary of Audit Findings:**
1. Zero existing rows violate referential integrity (`PRAGMA foreign_key_check` returned `0` rows across all 14 files).
2. `placement_agent.db`, `data/test_debug.db`, and backup snapshots contained legacy `ON DELETE NO ACTION` constraints on `interviews.analysis_id` and `interview_session_state.analysis_id`. Running `run_migrations()` upgrades those tables to `ON DELETE CASCADE` (migration `023_foreign_key_cascade_enforcement`) without losing valid rows.

---

## 4. Running `PRAGMA foreign_key_check` Manually

To verify any local or production SQLite database:

```bash
python3 -c '
import sqlite3, sys
path = sys.argv[1]
conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
conn.execute("PRAGMA foreign_keys = ON")
rows = conn.execute("PRAGMA foreign_key_check").fetchall()
print("Violations:", len(rows), rows)
sys.exit(1 if rows else 0)
' placement_agent.db
```
