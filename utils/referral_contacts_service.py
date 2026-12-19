"""
Private Referral & Networking Contacts Service (#1219)
======================================================
Stores private per-student referral/alumni contacts with outreach status
(`planned`, `messaged`, `replied`, `referred`), next follow-up date, and
optional link to a tracked application in `job_applications`.

Enforces:
- Strict owner-only access (read, create, edit, delete, and application link ownership).
- Bounded field lengths and safe HTTP/HTTPS URL validation.
- Output HTML escaping helpers alongside parameterized SQLite queries.
"""

from __future__ import annotations

import html
import sqlite3
import urllib.parse
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

ALLOWED_OUTREACH_STATUSES = ("planned", "messaged", "replied", "referred")

STATUS_LABELS: Dict[str, str] = {
    "planned": "Planned",
    "messaged": "Messaged",
    "replied": "Replied",
    "referred": "Referred",
}

FIELD_MAX_LENGTHS: Dict[str, int] = {
    "name": 100,
    "role": 100,
    "company": 100,
    "source": 60,
    "contact_link": 300,
    "notes": 500,
}


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    )
    return cursor.fetchone() is not None


def ensure_referral_contacts_table(conn: sqlite3.Connection) -> None:
    """Ensure `referral_contacts` table and indexes exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS referral_contacts (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT '',
            company TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT '',
            contact_link TEXT NOT NULL DEFAULT '',
            outreach_status TEXT NOT NULL DEFAULT 'planned',
            next_follow_up_date TEXT NOT NULL DEFAULT '',
            application_id TEXT,
            notes TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (application_id) REFERENCES job_applications(id) ON DELETE SET NULL
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_referral_contacts_owner "
        "ON referral_contacts(student_id, company)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_referral_contacts_followup "
        "ON referral_contacts(student_id, next_follow_up_date)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_referral_contacts_app "
        "ON referral_contacts(student_id, application_id)"
    )
    conn.commit()


def _clean_text(raw: Any, field: str, *, required: bool = False) -> str:
    max_len = FIELD_MAX_LENGTHS[field]
    text = " ".join(str(raw if raw is not None else "").strip().split())
    if required and not text:
        raise ValueError(f"{field.capitalize()} is required.")
    if len(text) > max_len:
        raise ValueError(f"{field.capitalize()} cannot exceed {max_len} characters.")
    return text


def _validate_contact_link(raw: Any) -> str:
    cleaned = str(raw if raw is not None else "").strip()
    if not cleaned:
        return ""
    if len(cleaned) > FIELD_MAX_LENGTHS["contact_link"]:
        raise ValueError(f"Contact link cannot exceed {FIELD_MAX_LENGTHS['contact_link']} characters.")
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("Contact link must be a valid http:// or https:// URL.")
    return cleaned


def _validate_status(raw: Any) -> str:
    norm = str(raw if raw is not None else "planned").strip().lower()
    if norm not in ALLOWED_OUTREACH_STATUSES:
        raise ValueError(
            f"Invalid outreach status '{raw}'. Allowed: {', '.join(ALLOWED_OUTREACH_STATUSES)}."
        )
    return norm


def _validate_follow_up_date(raw: Any) -> str:
    cleaned = str(raw if raw is not None else "").strip()
    if not cleaned:
        return ""
    try:
        return date.fromisoformat(cleaned[:10]).isoformat()
    except ValueError as exc:
        raise ValueError("next_follow_up_date must be formatted as YYYY-MM-DD.") from exc


def _verify_application_ownership(
    conn: sqlite3.Connection,
    student_id: str,
    application_id: Optional[str],
) -> Optional[str]:
    clean_app_id = str(application_id or "").strip()
    if not clean_app_id:
        return None
    if not _table_exists(conn, "job_applications"):
        raise ValueError("Tracked application not found.")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT student_id FROM job_applications WHERE id = ?",
        (clean_app_id,),
    )
    row = cursor.fetchone()
    if not row:
        raise LookupError("Linked application not found.")
    if str(row[0]).strip() != student_id:
        raise PermissionError("Cannot link a contact to another user's application.")
    return clean_app_id


def _format_contact_row(
    row: Any,
    app_lookup: Optional[Dict[str, Dict[str, str]]] = None,
    reference_date: Optional[date] = None,
) -> Dict[str, Any]:
    today = reference_date or datetime.now(timezone.utc).date()
    d = dict(row)
    follow_up_date = str(d.get("next_follow_up_date") or "").strip()
    is_due = False
    days_until: Optional[int] = None
    if follow_up_date:
        try:
            due_dt = date.fromisoformat(follow_up_date[:10])
            days_until = (due_dt - today).days
            is_due = days_until <= 0
        except ValueError:
            pass

    app_id = str(d.get("application_id") or "").strip() or None
    app_info = (app_lookup or {}).get(app_id) if app_id else None
    app_label = (
        f"{app_info['company_name']} — {app_info['role_title']} ({app_info['status']})"
        if app_info
        else ""
    )

    name_val = str(d.get("name") or "")
    role_val = str(d.get("role") or "")
    company_val = str(d.get("company") or "")
    source_val = str(d.get("source") or "")
    notes_val = str(d.get("notes") or "")
    status_val = str(d.get("outreach_status") or "planned")
    link_val = str(d.get("contact_link") or "")

    return {
        "id": str(d["id"]),
        "student_id": str(d["student_id"]),
        "name": name_val,
        "role": role_val,
        "company": company_val,
        "source": source_val,
        "contact_link": link_val,
        "outreach_status": status_val,
        "status_label": STATUS_LABELS.get(status_val, status_val.title()),
        "next_follow_up_date": follow_up_date,
        "is_follow_up_due": is_due,
        "days_until_follow_up": days_until,
        "application_id": app_id,
        "application_label": app_label,
        "application_url": f"/applications?search={urllib.parse.quote_plus(app_info['company_name'])}#row-{app_id}" if app_info and app_id else "",
        "notes": notes_val,
        "escaped": {
            "name": html.escape(name_val),
            "role": html.escape(role_val),
            "company": html.escape(company_val),
            "source": html.escape(source_val),
            "notes": html.escape(notes_val),
            "application_label": html.escape(app_label),
        },
        "created_at": str(d.get("created_at") or ""),
        "updated_at": str(d.get("updated_at") or ""),
    }


def _load_app_lookup(conn: sqlite3.Connection, student_id: str) -> Dict[str, Dict[str, str]]:
    if not _table_exists(conn, "job_applications"):
        return {}
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, company_name, role_title, status FROM job_applications WHERE student_id = ?",
        (student_id,),
    )
    return {
        str(r[0]): {
            "company_name": str(r[1] or ""),
            "role_title": str(r[2] or ""),
            "status": str(r[3] or "Applied"),
        }
        for r in cursor.fetchall()
    }


def create_referral_contact(
    student_id: str,
    payload: Dict[str, Any],
    *,
    conn: Optional[sqlite3.Connection] = None,
    reference_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Create a private referral/networking contact owned strictly by `student_id`."""
    sid = str(student_id or "").strip()
    if not sid:
        raise ValueError("student_id is required.")
    if not isinstance(payload, dict):
        raise ValueError("Contact payload must be a dictionary.")

    name = _clean_text(payload.get("name"), "name", required=True)
    role = _clean_text(payload.get("role"), "role", required=False)
    company = _clean_text(payload.get("company"), "company", required=True)
    source = _clean_text(payload.get("source"), "source", required=False)
    contact_link = _validate_contact_link(payload.get("contact_link") or payload.get("link"))
    outreach_status = _validate_status(payload.get("outreach_status") or payload.get("status") or "planned")
    next_follow_up = _validate_follow_up_date(payload.get("next_follow_up_date"))
    notes = _clean_text(payload.get("notes"), "notes", required=False)

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_referral_contacts_table(conn)
        linked_app_id = _verify_application_ownership(conn, sid, payload.get("application_id"))
        cid = f"cnt_{uuid.uuid4().hex[:12]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO referral_contacts (
                id, student_id, name, role, company, source, contact_link,
                outreach_status, next_follow_up_date, application_id, notes,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                sid,
                name,
                role,
                company,
                source,
                contact_link,
                outreach_status,
                next_follow_up,
                linked_app_id,
                notes,
                now_iso,
                now_iso,
            ),
        )
        conn.commit()
        cursor.execute(
            "SELECT * FROM referral_contacts WHERE id = ? AND student_id = ?",
            (cid, sid),
        )
        row = cursor.fetchone()
        app_lookup = _load_app_lookup(conn, sid)
        return _format_contact_row(row, app_lookup=app_lookup, reference_date=reference_date)
    finally:
        if close_after:
            conn.close()


def get_referral_contact(
    student_id: str,
    contact_id: str,
    *,
    conn: Optional[sqlite3.Connection] = None,
    reference_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Fetch one private contact, raising PermissionError/LookupError if not owned by `student_id`."""
    sid = str(student_id or "").strip()
    cid = str(contact_id or "").strip()
    if not sid or not cid:
        raise ValueError("student_id and contact_id are required.")

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_referral_contacts_table(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM referral_contacts WHERE id = ?", (cid,))
        row = cursor.fetchone()
        if not row:
            raise LookupError("Contact not found.")
        if str(row["student_id"]).strip() != sid:
            raise PermissionError("Only the owner can access this contact.")
        app_lookup = _load_app_lookup(conn, sid)
        return _format_contact_row(row, app_lookup=app_lookup, reference_date=reference_date)
    finally:
        if close_after:
            conn.close()


def update_referral_contact(
    student_id: str,
    contact_id: str,
    updates: Dict[str, Any],
    *,
    conn: Optional[sqlite3.Connection] = None,
    reference_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Edit an owned contact's fields, outreach status, follow-up date, or linked application."""
    sid = str(student_id or "").strip()
    cid = str(contact_id or "").strip()
    if not sid or not cid:
        raise ValueError("student_id and contact_id are required.")

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_referral_contacts_table(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM referral_contacts WHERE id = ?", (cid,))
        existing = cursor.fetchone()
        if not existing:
            raise LookupError("Contact not found.")
        if str(existing["student_id"]).strip() != sid:
            raise PermissionError("Only the owner can edit this contact.")

        name = _clean_text(updates["name"], "name", required=True) if "name" in updates else existing["name"]
        role = _clean_text(updates["role"], "role") if "role" in updates else existing["role"]
        company = _clean_text(updates["company"], "company", required=True) if "company" in updates else existing["company"]
        source = _clean_text(updates["source"], "source") if "source" in updates else existing["source"]
        if "contact_link" in updates or "link" in updates:
            link_val = _validate_contact_link(updates.get("contact_link", updates.get("link")))
        else:
            link_val = existing["contact_link"]

        if "outreach_status" in updates or "status" in updates:
            status_val = _validate_status(updates.get("outreach_status", updates.get("status")))
        else:
            status_val = existing["outreach_status"]

        if "next_follow_up_date" in updates:
            followup_val = _validate_follow_up_date(updates["next_follow_up_date"])
        else:
            followup_val = existing["next_follow_up_date"]

        if "application_id" in updates:
            app_id_val = _verify_application_ownership(conn, sid, updates.get("application_id"))
        else:
            app_id_val = existing["application_id"]

        notes = _clean_text(updates["notes"], "notes") if "notes" in updates else existing["notes"]
        now_iso = datetime.now(timezone.utc).isoformat()

        cursor.execute(
            """
            UPDATE referral_contacts
            SET name = ?, role = ?, company = ?, source = ?, contact_link = ?,
                outreach_status = ?, next_follow_up_date = ?, application_id = ?,
                notes = ?, updated_at = ?
            WHERE id = ? AND student_id = ?
            """,
            (
                name,
                role,
                company,
                source,
                link_val,
                status_val,
                followup_val,
                app_id_val,
                notes,
                now_iso,
                cid,
                sid,
            ),
        )
        conn.commit()
        cursor.execute("SELECT * FROM referral_contacts WHERE id = ? AND student_id = ?", (cid, sid))
        updated_row = cursor.fetchone()
        app_lookup = _load_app_lookup(conn, sid)
        return _format_contact_row(updated_row, app_lookup=app_lookup, reference_date=reference_date)
    finally:
        if close_after:
            conn.close()


def delete_referral_contact(
    student_id: str,
    contact_id: str,
    *,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """Delete a private contact owned by `student_id`; raises PermissionError for other users."""
    sid = str(student_id or "").strip()
    cid = str(contact_id or "").strip()
    if not sid or not cid:
        return False

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_referral_contacts_table(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT student_id FROM referral_contacts WHERE id = ?", (cid,))
        row = cursor.fetchone()
        if not row:
            return False
        if str(row["student_id"]).strip() != sid:
            raise PermissionError("Only the owner can delete this contact.")
        cursor.execute(
            "DELETE FROM referral_contacts WHERE id = ? AND student_id = ?",
            (cid, sid),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        if close_after:
            conn.close()


def list_referral_contacts(
    student_id: str,
    *,
    company_filter: str = "",
    status_filter: str = "",
    application_id: str = "",
    due_only: bool = False,
    reference_date: Optional[date] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """List only `student_id`'s private contacts with optional filtering."""
    sid = str(student_id or "").strip()
    if not sid:
        return []

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_referral_contacts_table(conn)
        cursor = conn.cursor()
        query = "SELECT * FROM referral_contacts WHERE student_id = ?"
        params: List[Any] = [sid]

        if company_filter.strip():
            query += " AND LOWER(company) LIKE ?"
            params.append(f"%{company_filter.strip().lower()}%")
        if status_filter.strip() and status_filter.strip().lower() != "all":
            query += " AND outreach_status = ?"
            params.append(_validate_status(status_filter))
        if application_id.strip():
            query += " AND application_id = ?"
            params.append(application_id.strip())

        query += " ORDER BY CASE WHEN next_follow_up_date != '' THEN 0 ELSE 1 END, next_follow_up_date ASC, updated_at DESC"
        rows = cursor.execute(query, params).fetchall()
        app_lookup = _load_app_lookup(conn, sid)
        items = [
            _format_contact_row(r, app_lookup=app_lookup, reference_date=reference_date)
            for r in rows
        ]
        if due_only:
            items = [i for i in items if i["is_follow_up_due"]]
        return items
    finally:
        if close_after:
            conn.close()


def get_due_contact_followups(
    student_id: str,
    *,
    reference_date: Optional[date] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """Return owner's contacts whose `next_follow_up_date` is today or overdue."""
    return list_referral_contacts(
        student_id,
        due_only=True,
        reference_date=reference_date,
        conn=conn,
    )


def sync_contact_followup_reminders(
    conn: sqlite3.Connection,
    student_id: str,
    *,
    today: Optional[date] = None,
    lead_days: int = 3,
) -> List[Dict[str, Any]]:
    """
    Scan `referral_contacts` for upcoming or due follow-up dates and upsert matching rows
    into `application_deadline_reminders` cleanly without duplicating reminder logic.
    """
    sid = str(student_id or "").strip()
    if not sid or not _table_exists(conn, "referral_contacts") or not _table_exists(conn, "application_deadline_reminders"):
        return []

    ref_day = today or datetime.now(timezone.utc).date()
    from datetime import timedelta
    max_scan_date = ref_day + timedelta(days=max(0, int(lead_days)))
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, name, role, company, outreach_status, next_follow_up_date
        FROM referral_contacts
        WHERE student_id = ? AND next_follow_up_date IS NOT NULL AND TRIM(next_follow_up_date) != ''
        """,
        (sid,),
    )
    upserted: List[Dict[str, Any]] = []
    for contact in cursor.fetchall():
        raw_d = str(contact[5] or "").strip()[:10]
        try:
            followup_dt = date.fromisoformat(raw_d)
        except ValueError:
            continue
        if followup_dt > max_scan_date:
            continue

        delta_days = (followup_dt - ref_day).days
        if delta_days < 0:
            urgency = "overdue"
        elif delta_days <= 1:
            urgency = "critical"
        elif delta_days <= 3:
            urgency = "upcoming"
        else:
            urgency = "approaching"

        c_name = str(contact[1] or "Contact").strip()
        c_role = f" ({contact[2]})" if contact[2] else ""
        c_company = str(contact[3] or "Networking").strip()
        title = f"Follow up: {c_name}{c_role}"
        deadline_str = followup_dt.isoformat()
        rem_id = str(uuid.uuid4())
        cursor.execute(
            """
            INSERT INTO application_deadline_reminders (
                id, student_id, source_type, source_id, title, company_name,
                deadline_date, urgency_level, is_acknowledged
            ) VALUES (?, ?, 'referral_contact', ?, ?, ?, ?, ?, 0)
            ON CONFLICT(student_id, source_id, deadline_date) DO UPDATE SET
                urgency_level = excluded.urgency_level,
                title = excluded.title
            """,
            (rem_id, sid, str(contact[0]), title, c_company, deadline_str, urgency),
        )
        upserted.append(
            {
                "student_id": sid,
                "source_type": "referral_contact",
                "source_id": str(contact[0]),
                "title": title,
                "company_name": c_company,
                "deadline_date": deadline_str,
                "urgency_level": urgency,
            }
        )
    conn.commit()
    return upserted
