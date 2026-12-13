"""
Roadmap Progress Context & Company-Switch Preservation Service.
================================================================
Stores roadmap task progress with role-level vs. company-specific context so
that switching target companies preserves shared role-level progress while
clearly identifying company-specific tasks without silently marking them complete.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from utils.database import get_db_connection

VALID_SCOPES = ("role", "company")
VALID_STATUSES = ("not_started", "in_progress", "completed", "skipped")


def _ensure_roadmap_progress_table(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS roadmap_task_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            task_key TEXT NOT NULL,
            scope TEXT NOT NULL DEFAULT 'role',
            target_role TEXT NOT NULL DEFAULT '',
            company_name TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'not_started',
            skip_reason TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(student_id, task_key, scope, target_role, company_name)
        )
        """
    )
    try:
        conn.execute("ALTER TABLE roadmap_task_progress ADD COLUMN skip_reason TEXT NOT NULL DEFAULT ''")
    except Exception:
        pass
    conn.commit()


def save_roadmap_task_progress(
    student_id: str,
    task_key: str,
    status: str,
    scope: str = "role",
    target_role: str = "",
    company_name: str = "",
    skip_reason: str = "",
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Persists roadmap task progress with role-level or company-specific context."""
    clean_scope = (scope or "role").strip().lower()
    if clean_scope not in VALID_SCOPES:
        raise ValueError(f"Invalid scope '{scope}'. Must be one of {VALID_SCOPES}.")

    clean_status = (status or "not_started").strip().lower()
    if clean_status not in VALID_STATUSES:
        raise ValueError(f"Invalid status '{status}'. Must be one of {VALID_STATUSES}.")

    clean_role = (target_role or "").strip().lower()
    clean_company = "" if clean_scope == "role" else (company_name or "").strip().lower()
    clean_reason = (skip_reason or "").strip() if clean_status == "skipped" else ""
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_db_connection(db_path) as conn:
        _ensure_roadmap_progress_table(conn)
        conn.execute(
            """
            INSERT INTO roadmap_task_progress (
                student_id, task_key, scope, target_role, company_name, status, skip_reason, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id, task_key, scope, target_role, company_name)
            DO UPDATE SET status = excluded.status, skip_reason = excluded.skip_reason, updated_at = excluded.updated_at
            """,
            (student_id.strip(), task_key.strip(), clean_scope, clean_role, clean_company, clean_status, clean_reason, now_iso),
        )
        conn.commit()

    return {
        "student_id": student_id.strip(),
        "task_key": task_key.strip(),
        "scope": clean_scope,
        "target_role": clean_role,
        "company_name": clean_company,
        "status": clean_status,
        "skip_reason": clean_reason,
        "updated_at": now_iso,
    }


def resolve_roadmap_progress_for_company(
    student_id: str,
    target_role: str,
    new_company: str,
    tasks: List[Dict[str, Any]],
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Resolves roadmap task statuses when switching to `new_company` for `target_role`.
    - Shared role-level tasks preserve their completed/in-progress status.
    - Company-specific tasks only restore progress recorded for `new_company`
      and are never silently marked complete from another company.
    """
    clean_role = (target_role or "").strip().lower()
    clean_company = (new_company or "").strip().lower()

    with get_db_connection(db_path) as conn:
        _ensure_roadmap_progress_table(conn)
        rows = conn.execute(
            """
            SELECT task_key, scope, target_role, company_name, status, skip_reason
            FROM roadmap_task_progress
            WHERE student_id = ? AND target_role = ?
            """,
            (student_id.strip(), clean_role),
        ).fetchall()

    role_progress: Dict[str, Dict[str, str]] = {}
    company_progress: Dict[str, Dict[str, str]] = {}
    for row in rows:
        r = dict(row)
        entry = {"status": r["status"], "skip_reason": r.get("skip_reason") or ""}
        if r["scope"] == "role":
            role_progress[r["task_key"]] = entry
        elif r["scope"] == "company" and r["company_name"] == clean_company:
            company_progress[r["task_key"]] = entry

    resolved_tasks: List[Dict[str, Any]] = []
    preserved_shared_count = 0
    company_specific_pending_count = 0
    completed_count = 0
    skipped_count = 0
    in_progress_count = 0
    not_started_count = 0

    for task in tasks:
        t = dict(task)
        key = str(t.get("task_key") or t.get("id") or "").strip()
        scope = (t.get("scope") or "role").strip().lower()
        if scope not in VALID_SCOPES:
            scope = "role"

        if scope == "role":
            entry = role_progress.get(key, {"status": "not_started", "skip_reason": ""})
            status = entry["status"]
            preserved = status in ("in_progress", "completed", "skipped")
            if preserved:
                preserved_shared_count += 1
            t["scope"] = "role"
            t["status"] = status
            t["skip_reason"] = entry["skip_reason"]
            t["preserved_from_role"] = preserved
            t["requires_company_attention"] = False
        else:
            entry = company_progress.get(key, {"status": "not_started", "skip_reason": ""})
            status = entry["status"]
            if status not in ("completed", "skipped"):
                company_specific_pending_count += 1
            t["scope"] = "company"
            t["status"] = status
            t["skip_reason"] = entry["skip_reason"]
            t["preserved_from_role"] = False
            t["requires_company_attention"] = status not in ("completed", "skipped")

        if status == "completed":
            completed_count += 1
        elif status == "skipped":
            skipped_count += 1
        elif status == "in_progress":
            in_progress_count += 1
        else:
            not_started_count += 1

        resolved_tasks.append(t)

    return {
        "tasks": resolved_tasks,
        "summary": {
            "target_role": target_role,
            "company_name": new_company,
            "total_count": len(resolved_tasks),
            "completed_count": completed_count,
            "skipped_count": skipped_count,
            "in_progress_count": in_progress_count,
            "not_started_count": not_started_count,
            "preserved_shared_count": preserved_shared_count,
            "company_specific_pending_count": company_specific_pending_count,
        },
    }
