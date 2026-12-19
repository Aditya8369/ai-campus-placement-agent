"""
Admin Bulk Company CSV Import Service (#1137)
=============================================
Provides safe, auditable CSV bulk importing for placement officers:
1. Parses uploaded CSV with strict size (bytes) and row-count guardrails.
2. Maps header columns (`name`, `website`, `rounds`, `eligibility`, `notes`,
   plus optional `industry` and `hiring_tier`).
3. Validates required fields, string lengths, and HTTP/HTTPS website URLs.
4. Previews rows into `valid_rows`, `duplicate_rows`, and `invalid_rows` with
   human-readable reasons without mutating the database.
5. Applies confirmed imports with configurable duplicate handling (`skip` or
   `update`) inside a database transaction and writes immutable audit logs.
6. Exports company directory rows and preview issue reports with CSV formula
   injection neutralization.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse

from utils.company_profile_manager import (
    VALID_HIRING_TIERS,
    ensure_company_profiles_table,
)
from utils.csv_export_service import sanitize_csv_cell
from utils.database import get_db_connection

logger = logging.getLogger(__name__)

# Upload & validation guardrails (#1137)
MAX_CSV_FILE_BYTES = 1 * 1024 * 1024  # 1 MB
MAX_CSV_IMPORT_ROWS = 500

MAX_COMPANY_NAME_LENGTH = 150
MAX_WEBSITE_LENGTH = 500
MAX_ROUNDS_LENGTH = 1000
MAX_ROUNDS_COUNT = 20
MAX_ROUND_ITEM_LENGTH = 120
MAX_ELIGIBILITY_LENGTH = 1000
MAX_NOTES_LENGTH = 2000
MAX_INDUSTRY_LENGTH = 100

VALID_DUPLICATE_STRATEGIES = {"skip", "update"}

_HOSTNAME_RE = re.compile(r"^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_FORMULA_TRIGGER_CHARS = ("=", "+", "-", "@", "\t", "\r")

HEADER_ALIASES = {
    "name": "name",
    "company": "name",
    "company_name": "name",
    "website": "website",
    "website_url": "website",
    "url": "website",
    "rounds": "rounds",
    "interview_rounds": "rounds",
    "hiring_workflow": "rounds",
    "eligibility": "eligibility",
    "eligibility_criteria": "eligibility",
    "criteria": "eligibility",
    "notes": "notes",
    "note": "notes",
    "remarks": "notes",
    "industry": "industry",
    "hiring_tier": "hiring_tier",
    "tier": "hiring_tier",
}


def sanitize_csv_export_cell(value: Any) -> str:
    """Neutralizes spreadsheet formula triggers including whitespace-padded triggers."""
    text = sanitize_csv_cell(value)
    if not text:
        return ""
    stripped = text.lstrip(" ")
    if stripped and stripped[0] in _FORMULA_TRIGGER_CHARS and not text.startswith("'"):
        return f"'{text}"
    return text


def ensure_company_import_audit_table(conn: sqlite3.Connection) -> None:
    """Ensures `company_profiles` (with eligibility/notes) and import audit log table exist."""
    ensure_company_profiles_table(conn)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS company_import_audit_logs (
            id TEXT PRIMARY KEY,
            admin_id TEXT NOT NULL,
            action TEXT NOT NULL DEFAULT 'bulk_import',
            filename TEXT,
            duplicate_strategy TEXT NOT NULL DEFAULT 'skip',
            total_rows INTEGER NOT NULL DEFAULT 0,
            created_count INTEGER NOT NULL DEFAULT 0,
            updated_count INTEGER NOT NULL DEFAULT 0,
            skipped_count INTEGER NOT NULL DEFAULT 0,
            invalid_count INTEGER NOT NULL DEFAULT 0,
            details_json TEXT,
            ip_address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_company_import_audit_created "
        "ON company_import_audit_logs(created_at DESC)"
    )
    conn.commit()


def validate_company_website_url(raw_url: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """
    Validates optional website URL: must be http:// or https:// with a valid hostname
    and no whitespace/control characters, within MAX_WEBSITE_LENGTH.
    """
    cleaned = (raw_url or "").strip()
    if not cleaned:
        return None, None
    if len(cleaned) > MAX_WEBSITE_LENGTH:
        return None, f"Website URL exceeds {MAX_WEBSITE_LENGTH} characters"
    if any(ch.isspace() for ch in cleaned):
        return None, "Website URL must not contain whitespace"

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https"):
        return None, "Website URL must start with http:// or https://"
    host = parsed.hostname or ""
    if not host or (host.lower() != "localhost" and not _HOSTNAME_RE.match(host)):
        return None, f"Website URL has an invalid host: '{cleaned}'"
    return cleaned, None


def parse_company_rounds(raw_rounds: Optional[str]) -> Tuple[List[str], Optional[str]]:
    """
    Parses a serialized hiring rounds string (`|`, `;`, `->`, comma, or JSON list)
    into a clean list while enforcing length and item limits.
    """
    cleaned = (raw_rounds or "").strip()
    if not cleaned:
        return [], None
    if len(cleaned) > MAX_ROUNDS_LENGTH:
        return [], f"Rounds exceeds maximum length of {MAX_ROUNDS_LENGTH} characters"

    items: List[str] = []
    if cleaned.startswith("["):
        try:
            loaded = json.loads(cleaned)
            if isinstance(loaded, list):
                items = [str(item).strip() for item in loaded if str(item).strip()]
        except (json.JSONDecodeError, TypeError):
            items = []

    if not items:
        if "|" in cleaned:
            parts = cleaned.split("|")
        elif ";" in cleaned:
            parts = cleaned.split(";")
        elif "->" in cleaned:
            parts = cleaned.split("->")
        else:
            parts = cleaned.split(",")
        items = [part.strip() for part in parts if part.strip()]

    if len(items) > MAX_ROUNDS_COUNT:
        return [], f"Too many hiring rounds (max {MAX_ROUNDS_COUNT})"

    for item in items:
        if len(item) > MAX_ROUND_ITEM_LENGTH:
            return [], f"Round name exceeds {MAX_ROUND_ITEM_LENGTH} characters"

    return items, None


def _decode_csv_bytes(
    csv_content: Union[str, bytes],
    max_bytes: int,
) -> Tuple[Optional[str], Optional[str]]:
    """Checks byte size limit and decodes CSV text safely."""
    if isinstance(csv_content, bytes):
        if len(csv_content) > max_bytes:
            return None, (
                f"CSV file exceeds maximum allowed size of "
                f"{max_bytes // (1024 * 1024) or 1} MB ({len(csv_content)} bytes)."
            )
        try:
            return csv_content.decode("utf-8-sig"), None
        except UnicodeDecodeError:
            return None, "CSV file must be UTF-8 encoded text."

    if isinstance(csv_content, str):
        raw_bytes = csv_content.encode("utf-8")
        if len(raw_bytes) > max_bytes:
            return None, (
                f"CSV content exceeds maximum allowed size of "
                f"{max_bytes // (1024 * 1024) or 1} MB ({len(raw_bytes)} bytes)."
            )
        return csv_content.lstrip("\ufeff"), None

    return None, "CSV content must be text or bytes."


def _map_csv_headers(raw_header: List[str]) -> Tuple[Dict[str, int], List[str]]:
    """Maps normalized CSV header names to expected fields and returns unrecognized columns."""
    col_map: Dict[str, int] = {}
    unknown_cols: List[str] = []
    for idx, col in enumerate(raw_header):
        normalized = col.strip().lower().replace(" ", "_").replace("-", "_")
        mapped = HEADER_ALIASES.get(normalized)
        if mapped and mapped not in col_map:
            col_map[mapped] = idx
        elif col.strip() and not mapped:
            unknown_cols.append(col.strip())
    return col_map, unknown_cols


def _get_cell(row: List[str], col_map: Dict[str, int], field_name: str) -> str:
    idx = col_map.get(field_name)
    if idx is None or idx >= len(row):
        return ""
    return row[idx].strip()


def _validate_and_normalize_row(
    row: List[str],
    row_number: int,
    col_map: Dict[str, int],
) -> Tuple[Dict[str, Any], List[str]]:
    """Validates a single CSV row and returns `(normalized_row, errors)`."""
    name = _get_cell(row, col_map, "name")
    website_raw = _get_cell(row, col_map, "website")
    rounds_raw = _get_cell(row, col_map, "rounds")
    eligibility = _get_cell(row, col_map, "eligibility")
    notes = _get_cell(row, col_map, "notes")
    industry = _get_cell(row, col_map, "industry") or "Technology"
    hiring_tier_raw = _get_cell(row, col_map, "hiring_tier")

    errors: List[str] = []
    if not name:
        errors.append("Missing required company name")
    elif len(name) > MAX_COMPANY_NAME_LENGTH:
        errors.append(f"Company name exceeds {MAX_COMPANY_NAME_LENGTH} characters")

    website, url_err = validate_company_website_url(website_raw)
    if url_err:
        errors.append(url_err)

    rounds_list, rounds_err = parse_company_rounds(rounds_raw)
    if rounds_err:
        errors.append(rounds_err)

    if len(eligibility) > MAX_ELIGIBILITY_LENGTH:
        errors.append(f"Eligibility exceeds {MAX_ELIGIBILITY_LENGTH} characters")

    if len(notes) > MAX_NOTES_LENGTH:
        errors.append(f"Notes exceed {MAX_NOTES_LENGTH} characters")

    if len(industry) > MAX_INDUSTRY_LENGTH:
        errors.append(f"Industry exceeds {MAX_INDUSTRY_LENGTH} characters")

    hiring_tier = "Tier 1"
    if hiring_tier_raw:
        matched_tier = next(
            (t for t in VALID_HIRING_TIERS if t.lower() == hiring_tier_raw.lower()),
            None,
        )
        if matched_tier is None:
            valid_list = ", ".join(sorted(VALID_HIRING_TIERS))
            errors.append(f"Invalid hiring_tier '{hiring_tier_raw}' (allowed: {valid_list})")
        else:
            hiring_tier = matched_tier

    normalized = {
        "row_number": row_number,
        "name": name,
        "website": website,
        "rounds": rounds_list,
        "rounds_display": " | ".join(rounds_list),
        "eligibility": eligibility or None,
        "notes": notes or None,
        "industry": industry,
        "hiring_tier": hiring_tier,
    }
    return normalized, errors


def parse_and_preview_company_csv(
    csv_content: Union[str, bytes],
    conn: Optional[sqlite3.Connection] = None,
    max_bytes: int = MAX_CSV_FILE_BYTES,
    max_rows: int = MAX_CSV_IMPORT_ROWS,
) -> Dict[str, Any]:
    """
    Parses, validates, and classifies company CSV rows into `valid_rows`,
    `duplicate_rows`, and `invalid_rows` without modifying the database.
    """
    decoded_text, decode_err = _decode_csv_bytes(csv_content, max_bytes=max_bytes)
    if decode_err or decoded_text is None:
        return {
            "success": False,
            "error": decode_err or "Invalid CSV content.",
            "total_rows": 0,
            "valid_count": 0,
            "duplicate_count": 0,
            "invalid_count": 0,
            "valid_rows": [],
            "duplicate_rows": [],
            "invalid_rows": [],
            "warnings": [],
        }

    if not decoded_text.strip():
        return {
            "success": False,
            "error": "The uploaded CSV file is empty.",
            "total_rows": 0,
            "valid_count": 0,
            "duplicate_count": 0,
            "invalid_count": 0,
            "valid_rows": [],
            "duplicate_rows": [],
            "invalid_rows": [],
            "warnings": [],
        }

    try:
        rows = list(csv.reader(io.StringIO(decoded_text)))
    except csv.Error as exc:
        return {
            "success": False,
            "error": f"Malformed CSV syntax: {exc}",
            "total_rows": 0,
            "valid_count": 0,
            "duplicate_count": 0,
            "invalid_count": 0,
            "valid_rows": [],
            "duplicate_rows": [],
            "invalid_rows": [],
            "warnings": [],
        }

    if not rows:
        return {
            "success": False,
            "error": "The uploaded CSV file contains no rows.",
            "total_rows": 0,
            "valid_count": 0,
            "duplicate_count": 0,
            "invalid_count": 0,
            "valid_rows": [],
            "duplicate_rows": [],
            "invalid_rows": [],
            "warnings": [],
        }

    col_map, unknown_cols = _map_csv_headers(rows[0])
    if "name" not in col_map:
        return {
            "success": False,
            "error": (
                "Missing required 'name' column in CSV header. "
                "Expected columns: name, website, rounds, eligibility, notes."
            ),
            "total_rows": 0,
            "valid_count": 0,
            "duplicate_count": 0,
            "invalid_count": 0,
            "valid_rows": [],
            "duplicate_rows": [],
            "invalid_rows": [],
            "warnings": [],
        }

    non_empty_indexed = [
        (idx + 2, r) for idx, r in enumerate(rows[1:]) if any(cell.strip() for cell in r)
    ]
    if not non_empty_indexed:
        return {
            "success": False,
            "error": "CSV contains a header row but no company data rows.",
            "total_rows": 0,
            "valid_count": 0,
            "duplicate_count": 0,
            "invalid_count": 0,
            "valid_rows": [],
            "duplicate_rows": [],
            "invalid_rows": [],
            "warnings": [],
        }

    if len(non_empty_indexed) > max_rows:
        return {
            "success": False,
            "error": (
                f"CSV exceeds maximum limit of {max_rows} rows "
                f"(found {len(non_empty_indexed)} rows)."
            ),
            "total_rows": len(non_empty_indexed),
            "valid_count": 0,
            "duplicate_count": 0,
            "invalid_count": len(non_empty_indexed),
            "valid_rows": [],
            "duplicate_rows": [],
            "invalid_rows": [
                {
                    "row_number": row_num,
                    "name": _get_cell(r, col_map, "name"),
                    "reason": f"Batch exceeds maximum limit of {max_rows} rows",
                    "errors": [f"Batch exceeds maximum limit of {max_rows} rows"],
                }
                for row_num, r in non_empty_indexed[:50]
            ],
            "warnings": [],
        }

    warnings: List[str] = []
    if unknown_cols:
        warnings.append(f"Ignored unrecognized CSV column(s): {', '.join(unknown_cols)}")

    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        ensure_company_profiles_table(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT id, company_name FROM company_profiles")
        existing_by_lower: Dict[str, Tuple[str, str]] = {}
        for db_row in cursor.fetchall():
            db_id = db_row["id"] if isinstance(db_row, (sqlite3.Row, dict)) else db_row[0]
            db_name = db_row["company_name"] if isinstance(db_row, (sqlite3.Row, dict)) else db_row[1]
            if db_name:
                existing_by_lower[str(db_name).strip().lower()] = (str(db_id), str(db_name))

        valid_rows: List[Dict[str, Any]] = []
        duplicate_rows: List[Dict[str, Any]] = []
        invalid_rows: List[Dict[str, Any]] = []
        seen_in_csv: Dict[str, int] = {}

        for row_num, raw_row in non_empty_indexed:
            normalized, errors = _validate_and_normalize_row(raw_row, row_num, col_map)
            if errors:
                invalid_rows.append(
                    {
                        **normalized,
                        "status": "invalid",
                        "errors": errors,
                        "reason": "; ".join(errors),
                    }
                )
                continue

            key = normalized["name"].lower()
            if key in existing_by_lower:
                existing_id, existing_name = existing_by_lower[key]
                duplicate_rows.append(
                    {
                        **normalized,
                        "status": "duplicate",
                        "duplicate_source": "database",
                        "existing_company_id": existing_id,
                        "existing_company_name": existing_name,
                        "reason": f"Company '{existing_name}' already exists in directory",
                    }
                )
            elif key in seen_in_csv:
                first_row = seen_in_csv[key]
                duplicate_rows.append(
                    {
                        **normalized,
                        "status": "duplicate",
                        "duplicate_source": "csv",
                        "existing_company_id": None,
                        "existing_company_name": normalized["name"],
                        "reason": f"Duplicate company name in CSV (first seen at row {first_row})",
                    }
                )
            else:
                seen_in_csv[key] = row_num
                valid_rows.append({**normalized, "status": "valid"})

        return {
            "success": True,
            "total_rows": len(non_empty_indexed),
            "valid_count": len(valid_rows),
            "duplicate_count": len(duplicate_rows),
            "invalid_count": len(invalid_rows),
            "valid_rows": valid_rows,
            "duplicate_rows": duplicate_rows,
            "invalid_rows": invalid_rows,
            "warnings": warnings,
        }
    finally:
        if close_after:
            conn.close()


def _upsert_company_row(
    cursor: sqlite3.Cursor,
    row_data: Dict[str, Any],
    mode: str,
    existing_id: Optional[str],
    now_iso: str,
) -> str:
    """Inserts a new company or updates non-empty imported columns on an existing company."""
    if mode == "create":
        comp_id = str(uuid.uuid4())
        cursor.execute(
            """
            INSERT INTO company_profiles (
                id, company_name, industry, website_url, hiring_tier,
                hiring_workflow_json, primary_tech_stack_json, eligibility,
                notes, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, '[]', ?, ?, 1, ?, ?)
            """,
            (
                comp_id,
                row_data["name"],
                row_data.get("industry") or "Technology",
                row_data.get("website"),
                row_data.get("hiring_tier") or "Tier 1",
                json.dumps(row_data.get("rounds") or []),
                row_data.get("eligibility"),
                row_data.get("notes"),
                now_iso,
                now_iso,
            ),
        )
        return comp_id

    set_clauses = ["updated_at = ?"]
    params: List[Any] = [now_iso]
    if row_data.get("website"):
        set_clauses.append("website_url = ?")
        params.append(row_data["website"])
    if row_data.get("rounds"):
        set_clauses.append("hiring_workflow_json = ?")
        params.append(json.dumps(row_data["rounds"]))
    if row_data.get("eligibility"):
        set_clauses.append("eligibility = ?")
        params.append(row_data["eligibility"])
    if row_data.get("notes"):
        set_clauses.append("notes = ?")
        params.append(row_data["notes"])
    if row_data.get("industry") and row_data.get("industry") != "Technology":
        set_clauses.append("industry = ?")
        params.append(row_data["industry"])
    params.append(existing_id)

    from utils.sql_safety import require_valid_identifier

    for clause in set_clauses:
        col_part = clause.split("=", 1)[0].strip()
        require_valid_identifier(col_part, kind="column")

    cursor.execute(
        "UPDATE company_profiles SET " + ", ".join(set_clauses) + " WHERE id = ?",
        params,
    )
    return str(existing_id)


def apply_company_csv_import(
    csv_content: Union[str, bytes],
    admin_id: str,
    duplicate_strategy: str = "skip",
    ip_address: Optional[str] = None,
    filename: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
    max_bytes: int = MAX_CSV_FILE_BYTES,
    max_rows: int = MAX_CSV_IMPORT_ROWS,
) -> Dict[str, Any]:
    """
    Applies a validated CSV import after explicit admin confirmation.
    - Creates valid rows in `company_profiles`.
    - Handles duplicates according to `duplicate_strategy` ('skip' or 'update').
    - Never inserts invalid rows.
    - Records an immutable entry in `company_import_audit_logs`.
    """
    strategy = (duplicate_strategy or "skip").strip().lower()
    if strategy not in VALID_DUPLICATE_STRATEGIES:
        raise ValueError(
            f"Invalid duplicate_strategy '{duplicate_strategy}'. Must be 'skip' or 'update'."
        )

    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        ensure_company_import_audit_table(conn)
        preview = parse_and_preview_company_csv(
            csv_content,
            conn=conn,
            max_bytes=max_bytes,
            max_rows=max_rows,
        )
        if not preview.get("success"):
            return {
                "success": False,
                "error": preview.get("error") or "CSV validation failed.",
                "preview": preview,
                "created_count": 0,
                "updated_count": 0,
                "skipped_count": 0,
                "invalid_count": preview.get("invalid_count", 0),
            }

        cursor = conn.cursor()
        now_iso = datetime.now(timezone.utc).isoformat()
        created_companies: List[Dict[str, Any]] = []
        updated_companies: List[Dict[str, Any]] = []
        skipped_rows: List[Dict[str, Any]] = []
        created_ids_by_lower: Dict[str, str] = {}

        for row in preview["valid_rows"]:
            new_id = _upsert_company_row(cursor, row, mode="create", existing_id=None, now_iso=now_iso)
            created_ids_by_lower[row["name"].lower()] = new_id
            created_companies.append({"id": new_id, "name": row["name"]})

        for row in preview["duplicate_rows"]:
            if strategy == "skip":
                skipped_rows.append({"name": row["name"], "reason": row["reason"]})
                continue

            target_id = row.get("existing_company_id") or created_ids_by_lower.get(row["name"].lower())
            if target_id:
                _upsert_company_row(cursor, row, mode="update", existing_id=target_id, now_iso=now_iso)
                updated_companies.append({"id": target_id, "name": row["name"]})
            else:
                skipped_rows.append({"name": row["name"], "reason": row["reason"]})

        audit_id = f"cimp_{uuid.uuid4().hex[:12]}"
        audit_details = {
            "created_names": [c["name"] for c in created_companies[:50]],
            "updated_names": [u["name"] for u in updated_companies[:50]],
            "skipped_count": len(skipped_rows),
            "invalid_count": preview["invalid_count"],
        }
        cursor.execute(
            """
            INSERT INTO company_import_audit_logs (
                id, admin_id, action, filename, duplicate_strategy,
                total_rows, created_count, updated_count, skipped_count,
                invalid_count, details_json, ip_address
            ) VALUES (?, ?, 'bulk_import', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                audit_id,
                str(admin_id or "admin"),
                (filename or "upload.csv")[:255],
                strategy,
                preview["total_rows"],
                len(created_companies),
                len(updated_companies),
                len(skipped_rows),
                preview["invalid_count"],
                json.dumps(audit_details),
                ip_address,
            ),
        )
        conn.commit()

        return {
            "success": True,
            "duplicate_strategy": strategy,
            "total_rows": preview["total_rows"],
            "created_count": len(created_companies),
            "updated_count": len(updated_companies),
            "skipped_count": len(skipped_rows),
            "invalid_count": preview["invalid_count"],
            "created_companies": created_companies,
            "updated_companies": updated_companies,
            "skipped_rows": skipped_rows,
            "invalid_rows": preview["invalid_rows"],
            "audit_log_id": audit_id,
        }
    finally:
        if close_after:
            conn.close()


def get_company_import_audit_logs(
    limit: int = 50,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """Retrieves immutable bulk company import audit log entries ordered newest first."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        ensure_company_import_audit_table(conn)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        safe_limit = max(1, min(int(limit or 50), 200))
        cursor.execute(
            """
            SELECT * FROM company_import_audit_logs
            ORDER BY created_at DESC, rowid DESC
            LIMIT ?
            """,
            (safe_limit,),
        )
        rows = cursor.fetchall()
        logs: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            try:
                item["details"] = json.loads(item.get("details_json") or "{}")
            except (json.JSONDecodeError, TypeError):
                item["details"] = {}
            logs.append(item)
        return logs
    finally:
        if close_after:
            conn.close()


def generate_company_import_template_csv() -> str:
    """Generates a downloadable sample CSV matching the company import schema."""
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
    writer.writerow(["name", "website", "rounds", "eligibility", "notes"])
    writer.writerow([
        "Acme Robotics",
        "https://acmerobotics.example.com",
        "Online Assessment | Technical Round 1 | System Design | HR",
        "CGPA >= 7.5, 0 active backlogs, CSE/ECE 2026",
        "Pre-placement talk at 10 AM in Auditorium",
    ])
    writer.writerow([
        "FinCloud Labs",
        "https://fincloud.example.com",
        "Coding Test | Hiring Manager | HR",
        "CGPA >= 7.0, All Engineering Branches",
        "6-month internship + PPO track",
    ])
    return output.getvalue()


def export_companies_to_csv(conn: Optional[sqlite3.Connection] = None) -> str:
    """Exports all company profiles to CSV with formula-injection neutralization."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        ensure_company_profiles_table(conn)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT company_name, website_url, hiring_workflow_json, eligibility, notes,
                   industry, hiring_tier, is_active
            FROM company_profiles
            ORDER BY LOWER(company_name) ASC
            """
        )
        output = io.StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
        writer.writerow([
            "name",
            "website",
            "rounds",
            "eligibility",
            "notes",
            "industry",
            "hiring_tier",
            "is_active",
        ])
        for row in cursor.fetchall():
            try:
                rounds_list = json.loads(row["hiring_workflow_json"] or "[]")
            except (json.JSONDecodeError, TypeError):
                rounds_list = []
            rounds_str = " | ".join(str(r) for r in rounds_list if str(r).strip())
            writer.writerow([
                sanitize_csv_export_cell(row["company_name"]),
                sanitize_csv_export_cell(row["website_url"] or ""),
                sanitize_csv_export_cell(rounds_str),
                sanitize_csv_export_cell(row["eligibility"] or ""),
                sanitize_csv_export_cell(row["notes"] or ""),
                sanitize_csv_export_cell(row["industry"] or ""),
                sanitize_csv_export_cell(row["hiring_tier"] or ""),
                "1" if row["is_active"] else "0",
            ])
        return output.getvalue()
    finally:
        if close_after:
            conn.close()


def export_preview_issues_csv(
    duplicate_rows: Optional[List[Dict[str, Any]]] = None,
    invalid_rows: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Exports preview duplicate/invalid rows safely with CSV injection protection."""
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
    writer.writerow(["row_number", "status", "name", "website", "rounds", "eligibility", "notes", "reason"])
    for item in (invalid_rows or []) + (duplicate_rows or []):
        writer.writerow([
            sanitize_csv_export_cell(item.get("row_number", "")),
            sanitize_csv_export_cell(item.get("status", "")),
            sanitize_csv_export_cell(item.get("name", "")),
            sanitize_csv_export_cell(item.get("website") or ""),
            sanitize_csv_export_cell(item.get("rounds_display") or ""),
            sanitize_csv_export_cell(item.get("eligibility") or ""),
            sanitize_csv_export_cell(item.get("notes") or ""),
            sanitize_csv_export_cell(item.get("reason") or ""),
        ])
    return output.getvalue()
