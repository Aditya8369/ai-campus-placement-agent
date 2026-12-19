"""
Controlled College & Branch Vocabulary Service (#1149)
======================================================
Provides:
1. Schema-validated canonical branch & college vocabularies (`data/branches.json`,
   `data/colleges.json`) with deployment extension support (`EXTRA_COLLEGES_PATH`,
   `EXTRA_BRANCHES_PATH`).
2. Punctuation- and case-insensitive normalization mapping common aliases
   (e.g., 'CSE', 'C.S.E.', 'Computer Science') to canonical names.
3. Accessible autocomplete suggestion search across canonical names and aliases.
4. Moderation queue for `'Other'` / unrecognized entries submitted by students.
5. Idempotent dry-run / apply migration helper to normalize existing free-text
   profile values in `student_profiles` and `student_batch_profiles`.
"""

from __future__ import annotations

import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import config
from db.connection import get_connection, transaction

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BRANCHES_PATH = _PROJECT_ROOT / "data" / "branches.json"
DEFAULT_BRANCHES_SCHEMA_PATH = _PROJECT_ROOT / "data" / "schemas" / "branches.schema.json"
DEFAULT_COLLEGES_PATH = _PROJECT_ROOT / "data" / "colleges.json"
DEFAULT_COLLEGES_SCHEMA_PATH = _PROJECT_ROOT / "data" / "schemas" / "colleges.schema.json"

_BRANCH_CODE_RE = re.compile(r"^[A-Z0-9_]{2,20}$")
_COLLEGE_ID_RE = re.compile(r"^[a-z0-9-]{2,80}$")
_PUNCT_RE = re.compile(r"[^\w\s]+")
_SPACE_RE = re.compile(r"\s+")


def normalize_token_key(text: Optional[str]) -> str:
    """
    Produces a punctuation-free, lowercase key for resilient alias matching.
    Note: preserves '&' meaning as 'and' and turns 'C.S.E.' -> 'c s e' vs compact 'cse'.
    """
    if not text:
        return ""
    raw = str(text).strip().lower().replace("&", " and ")
    # Collapse dots inside acronyms like C.S.E. or I.I.T. before stripping punctuation
    no_dots = re.sub(r"(?<=\w)\.(?=\w)", "", raw).replace(".", " ")
    cleaned = _PUNCT_RE.sub(" ", no_dots)
    return _SPACE_RE.sub(" ", cleaned).strip()


def _compact_key(text: Optional[str]) -> str:
    return normalize_token_key(text).replace(" ", "")


def ensure_vocabulary_moderation_table(cursor: Any) -> None:
    """Ensures `vocabulary_submissions` table exists."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vocabulary_submissions (
            id TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            raw_value TEXT NOT NULL,
            submitted_by TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            mapped_canonical TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            reviewed_at TIMESTAMP,
            reviewed_by TEXT
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_vocab_submissions_status_kind "
        "ON vocabulary_submissions (status, kind, created_at DESC)"
    )


def _validate_with_optional_jsonschema(payload: Any, schema_path: Path, errors: List[str]) -> None:
    if not schema_path.exists():
        return
    try:
        import jsonschema  # type: ignore

        schema_obj = json.loads(schema_path.read_text(encoding="utf-8"))
        jsonschema.validate(instance=payload, schema=schema_obj)
    except ImportError:
        pass
    except Exception as exc:
        errors.append(f"JSON Schema validation failed ({schema_path.name}): {exc}")


def validate_branches_data(payload: Any) -> Tuple[bool, List[str]]:
    """Validates `branches.json` structure, unique codes/canonicals, and non-overlapping aliases."""
    errors: List[str] = []
    if not isinstance(payload, dict):
        return False, ["Branches vocabulary must be a JSON object."]

    unknown_root = set(payload.keys()) - {"$schema", "version", "description", "branches"}
    if unknown_root:
        errors.append(f"Unexpected root keys in branches.json: {sorted(unknown_root)}")

    if not isinstance(payload.get("version"), str) or not payload["version"].strip():
        errors.append("branches.json requires non-empty string 'version'.")

    items = payload.get("branches")
    if not isinstance(items, list) or not items:
        return False, errors + ["branches.json requires a non-empty 'branches' array."]

    seen_codes = set()
    seen_canonicals = set()
    alias_owner: Dict[str, str] = {}

    for idx, entry in enumerate(items):
        prefix = f"branches[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object.")
            continue

        unknown_keys = set(entry.keys()) - {"code", "canonical", "aliases"}
        if unknown_keys:
            errors.append(f"{prefix} has unexpected keys: {sorted(unknown_keys)}")

        code = entry.get("code")
        canonical = entry.get("canonical")
        aliases = entry.get("aliases")

        if not isinstance(code, str) or not _BRANCH_CODE_RE.match(code):
            errors.append(f"{prefix}.code must match ^[A-Z0-9_]{{2,20}}$.")
        elif code in seen_codes:
            errors.append(f"Duplicate branch code '{code}' at {prefix}.")
        else:
            seen_codes.add(code)

        if not isinstance(canonical, str) or not (2 <= len(canonical.strip()) <= 120):
            errors.append(f"{prefix}.canonical must be 2-120 characters.")
        else:
            c_norm = normalize_token_key(canonical)
            if c_norm in seen_canonicals:
                errors.append(f"Duplicate canonical branch '{canonical}' at {prefix}.")
            seen_canonicals.add(c_norm)

        if not isinstance(aliases, list) or not aliases:
            errors.append(f"{prefix}.aliases must be a non-empty array of strings.")
        else:
            for a in aliases:
                if not isinstance(a, str) or not a.strip():
                    errors.append(f"{prefix}.aliases must contain non-empty strings.")
                    continue
                a_norm = normalize_token_key(a)
                if a_norm in alias_owner and alias_owner[a_norm] != code:
                    errors.append(
                        f"Alias '{a}' at {prefix} collides with branch '{alias_owner[a_norm]}'."
                    )
                elif code:
                    alias_owner[a_norm] = str(code)

    return len(errors) == 0, errors


def validate_colleges_data(payload: Any) -> Tuple[bool, List[str]]:
    """Validates `colleges.json` structure, unique IDs/canonicals, and non-overlapping aliases."""
    errors: List[str] = []
    if not isinstance(payload, dict):
        return False, ["Colleges vocabulary must be a JSON object."]

    unknown_root = set(payload.keys()) - {"$schema", "version", "description", "colleges"}
    if unknown_root:
        errors.append(f"Unexpected root keys in colleges.json: {sorted(unknown_root)}")

    if not isinstance(payload.get("version"), str) or not payload["version"].strip():
        errors.append("colleges.json requires non-empty string 'version'.")

    items = payload.get("colleges")
    if not isinstance(items, list) or not items:
        return False, errors + ["colleges.json requires a non-empty 'colleges' array."]

    seen_ids = set()
    seen_canonicals = set()
    alias_owner: Dict[str, str] = {}

    for idx, entry in enumerate(items):
        prefix = f"colleges[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object.")
            continue

        unknown_keys = set(entry.keys()) - {"id", "canonical", "aliases", "domain"}
        if unknown_keys:
            errors.append(f"{prefix} has unexpected keys: {sorted(unknown_keys)}")

        col_id = entry.get("id")
        canonical = entry.get("canonical")
        aliases = entry.get("aliases")

        if not isinstance(col_id, str) or not _COLLEGE_ID_RE.match(col_id):
            errors.append(f"{prefix}.id must match ^[a-z0-9-]{{2,80}}$.")
        elif col_id in seen_ids:
            errors.append(f"Duplicate college id '{col_id}' at {prefix}.")
        else:
            seen_ids.add(col_id)

        if not isinstance(canonical, str) or not (2 <= len(canonical.strip()) <= 150):
            errors.append(f"{prefix}.canonical must be 2-150 characters.")
        else:
            c_norm = normalize_token_key(canonical)
            if c_norm in seen_canonicals:
                errors.append(f"Duplicate canonical college '{canonical}' at {prefix}.")
            seen_canonicals.add(c_norm)

        if not isinstance(aliases, list) or not aliases:
            errors.append(f"{prefix}.aliases must be a non-empty array of strings.")
        else:
            for a in aliases:
                if not isinstance(a, str) or not a.strip():
                    errors.append(f"{prefix}.aliases must contain non-empty strings.")
                    continue
                a_norm = normalize_token_key(a)
                if a_norm in alias_owner and alias_owner[a_norm] != col_id:
                    errors.append(
                        f"Alias '{a}' at {prefix} collides with college '{alias_owner[a_norm]}'."
                    )
                elif col_id:
                    alias_owner[a_norm] = str(col_id)

    return len(errors) == 0, errors


def validate_vocabulary_files(
    branches_path: Optional[Path] = None,
    branches_schema_path: Optional[Path] = None,
    colleges_path: Optional[Path] = None,
    colleges_schema_path: Optional[Path] = None,
) -> Tuple[bool, List[str]]:
    """Validates both `data/branches.json` and `data/colleges.json` against schemas."""
    errors: List[str] = []
    b_path = Path(branches_path or DEFAULT_BRANCHES_PATH)
    b_schema = Path(branches_schema_path or DEFAULT_BRANCHES_SCHEMA_PATH)
    c_path = Path(colleges_path or DEFAULT_COLLEGES_PATH)
    c_schema = Path(colleges_schema_path or DEFAULT_COLLEGES_SCHEMA_PATH)

    for label, d_path, s_path, fn in (
        ("branches", b_path, b_schema, validate_branches_data),
        ("colleges", c_path, c_schema, validate_colleges_data),
    ):
        if not d_path.exists():
            errors.append(f"{label} data file missing: {d_path}")
            continue
        try:
            payload = json.loads(d_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Failed to parse {d_path}: {exc}")
            continue
        _ok, item_errors = fn(payload)
        errors.extend(item_errors)
        _validate_with_optional_jsonschema(payload, s_path, errors)

    return len(errors) == 0, errors


def _load_json_safe(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        logger.warning(f"Failed reading vocabulary file {path}: {exc}")
        return {}


def load_branch_vocabulary(
    branches_path: Optional[Path] = None,
    extra_branches_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Loads canonical branches and optional deployment extension branches."""
    base_data = _load_json_safe(Path(branches_path or DEFAULT_BRANCHES_PATH))
    entries = list(base_data.get("branches") or [])

    ext_raw = extra_branches_path or getattr(config, "EXTRA_BRANCHES_PATH", "") or os.getenv("EXTRA_BRANCHES_PATH", "")
    if ext_raw:
        ext_data = _load_json_safe(Path(ext_raw))
        ext_items = ext_data.get("branches") if isinstance(ext_data, dict) else []
        if isinstance(ext_items, list):
            by_code = {str(e.get("code") or "").upper(): dict(e) for e in entries if e.get("code")}
            for item in ext_items:
                if not isinstance(item, dict) or not item.get("canonical"):
                    continue
                code = str(item.get("code") or item["canonical"][:12]).strip().upper().replace(" ", "_")
                if code in by_code:
                    merged_aliases = list(dict.fromkeys(list(by_code[code].get("aliases") or []) + list(item.get("aliases") or [])))
                    by_code[code]["aliases"] = merged_aliases
                else:
                    by_code[code] = {
                        "code": code,
                        "canonical": str(item["canonical"]).strip(),
                        "aliases": list(item.get("aliases") or [str(item["canonical"]).strip()]),
                    }
            entries = list(by_code.values())

    return entries


def load_college_vocabulary(
    colleges_path: Optional[Path] = None,
    extra_colleges_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Loads canonical colleges plus optional deployment overrides/extensions."""
    base_data = _load_json_safe(Path(colleges_path or DEFAULT_COLLEGES_PATH))
    entries = list(base_data.get("colleges") or [])

    ext_raw = extra_colleges_path or getattr(config, "EXTRA_COLLEGES_PATH", "") or os.getenv("EXTRA_COLLEGES_PATH", "")
    if ext_raw:
        ext_data = _load_json_safe(Path(ext_raw))
        ext_items = ext_data.get("colleges") if isinstance(ext_data, dict) else []
        if isinstance(ext_items, list):
            by_norm = {normalize_token_key(e.get("canonical")): dict(e) for e in entries if e.get("canonical")}
            for item in ext_items:
                if isinstance(item, str) and item.strip():
                    c_name = item.strip()
                    norm = normalize_token_key(c_name)
                    if norm not in by_norm:
                        by_norm[norm] = {
                            "id": re.sub(r"[^a-z0-9]+", "-", norm).strip("-") or "custom-college",
                            "canonical": c_name,
                            "aliases": [c_name],
                        }
                elif isinstance(item, dict) and item.get("canonical"):
                    c_name = str(item["canonical"]).strip()
                    norm = normalize_token_key(c_name)
                    if norm in by_norm:
                        merged = list(dict.fromkeys(list(by_norm[norm].get("aliases") or []) + list(item.get("aliases") or [])))
                        by_norm[norm]["aliases"] = merged
                    else:
                        by_norm[norm] = {
                            "id": str(item.get("id") or re.sub(r"[^a-z0-9]+", "-", norm).strip("-")),
                            "canonical": c_name,
                            "aliases": list(item.get("aliases") or [c_name]),
                            "domain": item.get("domain"),
                        }
            entries = list(by_norm.values())

    return entries


def normalize_branch(
    raw_value: Optional[str],
    *,
    branches_path: Optional[Path] = None,
    extra_branches_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Resolves a raw branch/department input (canonical name, code, or alias like 'C.S.E.')
    to its canonical name (`Computer Science & Engineering`).
    """
    cleaned = str(raw_value or "").strip()
    if not cleaned:
        return {"raw": "", "canonical": "", "code": None, "matched": False, "is_other": False}

    if cleaned.lower() in ("other", "__other__"):
        return {"raw": cleaned, "canonical": "Other", "code": None, "matched": False, "is_other": True}

    norm = normalize_token_key(cleaned)
    compact = _compact_key(cleaned)
    vocab = load_branch_vocabulary(branches_path=branches_path, extra_branches_path=extra_branches_path)

    for entry in vocab:
        canonical = str(entry.get("canonical") or "").strip()
        code = str(entry.get("code") or "").strip()
        candidates = [canonical, code] + list(entry.get("aliases") or [])
        for cand in candidates:
            if normalize_token_key(cand) == norm or _compact_key(cand) == compact:
                return {
                    "raw": cleaned,
                    "canonical": canonical,
                    "code": code,
                    "matched": True,
                    "is_other": False,
                }

    return {"raw": cleaned, "canonical": cleaned, "code": None, "matched": False, "is_other": True}


def get_branch_code(raw_value: Optional[str]) -> Optional[str]:
    """Returns canonical branch code (e.g. 'CSE') for a raw name or alias, if matched."""
    result = normalize_branch(raw_value)
    return result.get("code") if result.get("matched") else None


def normalize_college(
    raw_value: Optional[str],
    *,
    colleges_path: Optional[Path] = None,
    extra_colleges_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Resolves a raw college input (canonical name, abbreviation, or domain alias)
    to its canonical name (`IIT Bombay`, `Stanford University`, etc.).
    """
    cleaned = str(raw_value or "").strip()
    if not cleaned:
        return {"raw": "", "canonical": "", "id": None, "matched": False, "is_other": False}

    if cleaned.lower() in ("other", "__other__"):
        return {"raw": cleaned, "canonical": "Other", "id": None, "matched": False, "is_other": True}

    norm = normalize_token_key(cleaned)
    compact = _compact_key(cleaned)
    vocab = load_college_vocabulary(colleges_path=colleges_path, extra_colleges_path=extra_colleges_path)

    for entry in vocab:
        canonical = str(entry.get("canonical") or "").strip()
        col_id = str(entry.get("id") or "").strip()
        candidates = [canonical] + list(entry.get("aliases") or [])
        if entry.get("domain"):
            candidates.append(str(entry["domain"]))
        for cand in candidates:
            if normalize_token_key(cand) == norm or _compact_key(cand) == compact:
                return {
                    "raw": cleaned,
                    "canonical": canonical,
                    "id": col_id,
                    "matched": True,
                    "is_other": False,
                }

    return {"raw": cleaned, "canonical": cleaned, "id": None, "matched": False, "is_other": True}


def suggest_branches(
    query: str = "",
    *,
    limit: int = 10,
    branches_path: Optional[Path] = None,
    extra_branches_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Searches canonical branches and aliases, ranking prefix/exact alias matches first."""
    safe_limit = max(1, min(50, int(limit or 10)))
    q_norm = normalize_token_key(query)
    q_compact = _compact_key(query)
    vocab = load_branch_vocabulary(branches_path=branches_path, extra_branches_path=extra_branches_path)

    scored: List[Tuple[int, Dict[str, Any]]] = []
    for entry in vocab:
        canonical = str(entry.get("canonical") or "")
        code = str(entry.get("code") or "")
        aliases = [str(a) for a in (entry.get("aliases") or [])]

        if not q_norm:
            scored.append((3, {"code": code, "canonical": canonical, "aliases": aliases, "matched_alias": None}))
            continue

        c_norm = normalize_token_key(canonical)
        c_compact = _compact_key(canonical)
        if c_norm == q_norm or _compact_key(code) == q_compact:
            scored.append((0, {"code": code, "canonical": canonical, "aliases": aliases, "matched_alias": code if _compact_key(code) == q_compact else None}))
            continue

        matched_alias = None
        best_rank = None
        if c_norm.startswith(q_norm):
            best_rank = 1
        elif q_norm in c_norm or (q_compact and q_compact in c_compact):
            best_rank = 2

        for alias in aliases:
            a_norm = normalize_token_key(alias)
            a_comp = _compact_key(alias)
            if a_norm == q_norm or (q_compact and a_comp == q_compact):
                best_rank = 0
                matched_alias = alias
                break
            if a_norm.startswith(q_norm) or (q_compact and a_comp.startswith(q_compact)):
                if best_rank is None or 1 < best_rank:
                    best_rank = 1
                    matched_alias = alias
            elif q_norm in a_norm or (q_compact and q_compact in a_comp):
                if best_rank is None or 2 < best_rank:
                    best_rank = 2
                    matched_alias = alias

        if best_rank is not None:
            scored.append((best_rank, {"code": code, "canonical": canonical, "aliases": aliases, "matched_alias": matched_alias}))

    scored.sort(key=lambda pair: (pair[0], pair[1]["canonical"]))
    return [item for _, item in scored[:safe_limit]]


def suggest_colleges(
    query: str = "",
    *,
    limit: int = 10,
    colleges_path: Optional[Path] = None,
    extra_colleges_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Searches canonical colleges and aliases, ranking prefix/exact alias matches first."""
    safe_limit = max(1, min(50, int(limit or 10)))
    q_norm = normalize_token_key(query)
    q_compact = _compact_key(query)
    vocab = load_college_vocabulary(colleges_path=colleges_path, extra_colleges_path=extra_colleges_path)

    scored: List[Tuple[int, Dict[str, Any]]] = []
    for entry in vocab:
        canonical = str(entry.get("canonical") or "")
        col_id = str(entry.get("id") or "")
        aliases = [str(a) for a in (entry.get("aliases") or [])]

        if not q_norm:
            scored.append((3, {"id": col_id, "canonical": canonical, "aliases": aliases, "matched_alias": None}))
            continue

        c_norm = normalize_token_key(canonical)
        c_compact = _compact_key(canonical)
        if c_norm == q_norm or (q_compact and c_compact == q_compact):
            scored.append((0, {"id": col_id, "canonical": canonical, "aliases": aliases, "matched_alias": None}))
            continue

        matched_alias = None
        best_rank = None
        if c_norm.startswith(q_norm):
            best_rank = 1
        elif q_norm in c_norm or (q_compact and q_compact in c_compact):
            best_rank = 2

        for alias in aliases:
            a_norm = normalize_token_key(alias)
            a_comp = _compact_key(alias)
            if a_norm == q_norm or (q_compact and a_comp == q_compact):
                best_rank = 0
                matched_alias = alias
                break
            if a_norm.startswith(q_norm) or (q_compact and a_comp.startswith(q_compact)):
                if best_rank is None or 1 < best_rank:
                    best_rank = 1
                    matched_alias = alias
            elif q_norm in a_norm or (q_compact and q_compact in a_comp):
                if best_rank is None or 2 < best_rank:
                    best_rank = 2
                    matched_alias = alias

        if best_rank is not None:
            scored.append((best_rank, {"id": col_id, "canonical": canonical, "aliases": aliases, "matched_alias": matched_alias}))

    scored.sort(key=lambda pair: (pair[0], pair[1]["canonical"]))
    return [item for _, item in scored[:safe_limit]]


def submit_vocabulary_moderation(
    kind: str,
    raw_value: str,
    submitted_by: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Queues an unrecognized `'Other'` college or branch value for maintainer review.
    Deduplicates active pending submissions with the same normalized `(kind, raw_value)`.
    """
    clean_kind = (kind or "").strip().lower()
    clean_val = (raw_value or "").strip()
    if clean_kind not in ("college", "branch") or not clean_val or clean_val.lower() in ("other", "__other__"):
        return None

    norm_raw = normalize_token_key(clean_val)
    with transaction(db_path) as cursor:
        ensure_vocabulary_moderation_table(cursor)
        cursor.execute(
            "SELECT id, raw_value, status, created_at FROM vocabulary_submissions WHERE kind = ? AND status = 'pending'",
            (clean_kind,),
        )
        for existing in cursor.fetchall():
            if normalize_token_key(existing[1]) == norm_raw:
                return {
                    "id": str(existing[0]),
                    "kind": clean_kind,
                    "raw_value": str(existing[1]),
                    "status": str(existing[2]),
                    "duplicate": True,
                }

        sub_id = f"voc-{uuid.uuid4().hex[:12]}"
        cursor.execute(
            """
            INSERT INTO vocabulary_submissions (id, kind, raw_value, submitted_by, status)
            VALUES (?, ?, ?, ?, 'pending')
            """,
            (sub_id, clean_kind, clean_val[:150], (submitted_by or "anonymous").strip()[:100]),
        )
        return {
            "id": sub_id,
            "kind": clean_kind,
            "raw_value": clean_val[:150],
            "status": "pending",
            "duplicate": False,
        }


def list_vocabulary_submissions(
    status: Optional[str] = "pending",
    kind: Optional[str] = None,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Lists submitted `'Other'` college/branch moderation items."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        ensure_vocabulary_moderation_table(cursor)
        conn.commit()

        clauses = []
        params: List[Any] = []
        if status and status.lower() != "all":
            clauses.append("status = ?")
            params.append(status.strip().lower())
        if kind and kind.lower() in ("college", "branch"):
            clauses.append("kind = ?")
            params.append(kind.strip().lower())

        from utils.sql_safety import build_select_sql, build_where_sql

        where_sql = build_where_sql(clauses)
        cursor.execute(
            build_select_sql(
                "vocabulary_submissions",
                columns=(
                    "id",
                    "kind",
                    "raw_value",
                    "submitted_by",
                    "status",
                    "mapped_canonical",
                    "created_at",
                    "reviewed_at",
                    "reviewed_by",
                ),
                where_sql=where_sql,
                order_by_sql="ORDER BY created_at DESC",
                table_allowlist={"vocabulary_submissions"},
            ),
            tuple(params),
        )
        return [dict(row) for row in cursor.fetchall()]


def moderate_vocabulary_submission(
    submission_id: str,
    action: str,
    mapped_canonical: Optional[str] = None,
    reviewed_by: str = "admin",
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Approves, merges into a canonical name, or rejects a custom `'Other'` submission.
    When approved/merged, also updates matching `student_profiles` rows to `mapped_canonical`.
    """
    clean_action = (action or "").strip().lower()
    if clean_action not in ("approve", "merge", "reject"):
        raise ValueError("Action must be one of: approve, merge, reject.")

    now_iso = datetime.now(timezone.utc).isoformat()
    with transaction(db_path) as cursor:
        ensure_vocabulary_moderation_table(cursor)
        cursor.execute(
            "SELECT id, kind, raw_value, status FROM vocabulary_submissions WHERE id = ?",
            (submission_id,),
        )
        row = cursor.fetchone()
        if not row:
            raise KeyError(f"Vocabulary submission '{submission_id}' not found.")

        kind = str(row[1])
        raw_value = str(row[2])

        if clean_action == "reject":
            new_status = "rejected"
            final_canonical = None
            profiles_updated = 0
        else:
            new_status = "approved" if clean_action == "approve" else "merged"
            candidate = (mapped_canonical or raw_value).strip()
            if kind == "branch":
                norm_res = normalize_branch(candidate)
            else:
                norm_res = normalize_college(candidate)
            final_canonical = norm_res["canonical"] if norm_res["matched"] else candidate

            from utils.sql_safety import build_update_sql, require_allowlisted

            col_name = require_allowlisted(
                "department" if kind == "branch" else "college",
                ("department", "college"),
                kind="column",
            )
            cursor.execute(
                build_update_sql(
                    "student_profiles",
                    col_name + " = ?, updated_at = CURRENT_TIMESTAMP",
                    "WHERE LOWER(TRIM(" + col_name + ")) = LOWER(TRIM(?))",
                    table_allowlist={"student_profiles"},
                ),
                (final_canonical, raw_value),
            )
            profiles_updated = cursor.rowcount

        cursor.execute(
            """
            UPDATE vocabulary_submissions
            SET status = ?, mapped_canonical = ?, reviewed_at = ?, reviewed_by = ?
            WHERE id = ?
            """,
            (new_status, final_canonical, now_iso, reviewed_by, submission_id),
        )

    return {
        "id": submission_id,
        "kind": kind,
        "raw_value": raw_value,
        "status": new_status,
        "mapped_canonical": final_canonical,
        "profiles_updated": profiles_updated,
    }


def normalize_existing_profiles(
    dry_run: bool = True,
    db_path: Optional[str] = None,
    branches_path: Optional[Path] = None,
    colleges_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Scans `student_profiles` (and `student_batch_profiles` if present) and maps free-text
    `college` and `department` values to canonical vocabulary names.
    When `dry_run=True`, performs zero writes and returns planned changes.
    """
    changes: List[Dict[str, Any]] = []
    unmatched: List[Dict[str, Any]] = []
    profiles_scanned = 0

    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='student_profiles'")
        has_profiles = cursor.fetchone() is not None

        if has_profiles:
            cursor.execute("SELECT student_id, college, department FROM student_profiles")
            for row in cursor.fetchall():
                profiles_scanned += 1
                s_id = str(row[0])
                raw_college = row[1]
                raw_dept = row[2]

                new_college = raw_college
                new_dept = raw_dept

                if raw_college and str(raw_college).strip():
                    c_res = normalize_college(raw_college, colleges_path=colleges_path)
                    if c_res["matched"] and c_res["canonical"] != str(raw_college).strip():
                        new_college = c_res["canonical"]
                        changes.append({
                            "table": "student_profiles",
                            "record_id": s_id,
                            "field": "college",
                            "old_value": raw_college,
                            "new_value": new_college,
                        })
                    elif not c_res["matched"]:
                        unmatched.append({"table": "student_profiles", "record_id": s_id, "field": "college", "value": raw_college})

                if raw_dept and str(raw_dept).strip():
                    b_res = normalize_branch(raw_dept, branches_path=branches_path)
                    if b_res["matched"] and b_res["canonical"] != str(raw_dept).strip():
                        new_dept = b_res["canonical"]
                        changes.append({
                            "table": "student_profiles",
                            "record_id": s_id,
                            "field": "department",
                            "old_value": raw_dept,
                            "new_value": new_dept,
                        })
                    elif not b_res["matched"]:
                        unmatched.append({"table": "student_profiles", "record_id": s_id, "field": "department", "value": raw_dept})

        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='student_batch_profiles'")
        has_batch = cursor.fetchone() is not None
        if has_batch:
            cursor.execute("SELECT user_id, department FROM student_batch_profiles")
            for row in cursor.fetchall():
                u_id = str(row[0])
                raw_dept = row[1]
                if raw_dept and str(raw_dept).strip():
                    b_res = normalize_branch(raw_dept, branches_path=branches_path)
                    if b_res["matched"] and b_res["canonical"] != str(raw_dept).strip():
                        changes.append({
                            "table": "student_batch_profiles",
                            "record_id": u_id,
                            "field": "department",
                            "old_value": raw_dept,
                            "new_value": b_res["canonical"],
                        })

    applied_count = 0
    if not dry_run and changes:
        from utils.sql_safety import build_update_sql, require_allowlisted

        with transaction(db_path) as cursor:
            for item in changes:
                if item["table"] == "student_profiles":
                    col = require_allowlisted(
                        "college" if item["field"] == "college" else "department",
                        ("college", "department"),
                        kind="column",
                    )
                    cursor.execute(
                        build_update_sql(
                            "student_profiles",
                            col + " = ?, updated_at = CURRENT_TIMESTAMP",
                            "WHERE student_id = ?",
                            table_allowlist={"student_profiles"},
                        ),
                        (item["new_value"], item["record_id"]),
                    )
                    applied_count += cursor.rowcount
                elif item["table"] == "student_batch_profiles":
                    cursor.execute(
                        "UPDATE student_batch_profiles SET department = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                        (item["new_value"], item["record_id"]),
                    )
                    applied_count += cursor.rowcount

    return {
        "dry_run": bool(dry_run),
        "profiles_scanned": profiles_scanned,
        "updates_planned": len(changes),
        "updates_applied": applied_count,
        "changes": changes,
        "unmatched": unmatched,
    }
