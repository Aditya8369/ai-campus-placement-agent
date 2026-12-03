"""
Database Data Dictionary Generator & Staleness Checker (#1145)
==============================================================
Introspects all tables and columns across `db/migrations.py` and service DDL
statements in `utils/*.py`, merges human descriptions and personal-data
classifications from `data/data_dictionary_annotations.json`, and generates or
validates `docs/DATA_DICTIONARY.md`.

Usage:
  python scripts/generate_data_dictionary.py          # Write docs/DATA_DICTIONARY.md
  python scripts/generate_data_dictionary.py --check  # Exit 1 if stale or missing
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_ANNOTATIONS_PATH = PROJECT_ROOT / "data" / "data_dictionary_annotations.json"
DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "docs" / "DATA_DICTIONARY.md"

_CREATE_TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([a-zA-Z0-9_]+)\s*\(",
    re.IGNORECASE,
)
_ALTER_COL_RE = re.compile(
    r"ALTER\s+TABLE\s+([a-zA-Z0-9_]+)\s+ADD\s+COLUMN\s+[^;\"']+",
    re.IGNORECASE,
)

# Fallback personal-data heuristic rules keyed by exact/substring column match
_PII_COLUMN_RULES: List[Tuple[Tuple[str, ...], str, str, str]] = [
    (
        ("password_hash", "two_factor_secret", "two_factor_backup_codes", "secret", "code_hash"),
        "Credentials",
        "account_delete",
        "Cryptographic credential or authentication secret.",
    ),
    (
        ("token_hash", "token", "verification_token", "confirm_token", "cancel_token"),
        "Auth / Verification Token",
        "ephemeral_token",
        "Single-use or session authentication token.",
    ),
    (
        ("ip_address", "client_ip", "remote_ip"),
        "Network / IP",
        "ip_anonymization",
        "Client network address (anonymized via ANONYMIZE_IPS where applicable).",
    ),
    (
        ("email", "new_email", "old_email", "recipient_email", "contact_email"),
        "Contact Info",
        "account_delete",
        "Email address used for identification or notifications.",
    ),
    (
        ("phone", "contact_phone", "mobile"),
        "Contact Info",
        "account_delete",
        "Telephone number supplied by user.",
    ),
    (
        ("full_name", "student_name", "user_name", "username", "author_name", "name"),
        "Identity",
        "account_delete",
        "Display or person name.",
    ),
    (
        ("student_id", "user_id", "owner_id", "submitted_by", "created_by", "requester_id", "reviewer_id"),
        "Account Identifier",
        "account_delete",
        "Identifier linking record to a user account.",
    ),
    (
        (
            "resume_text",
            "extracted_resume_text",
            "results_json",
            "answers_json",
            "questions_json",
            "answer_text",
            "essay_text",
            "transcript",
            "audio_path",
            "code",
            "submitted_code",
            "notes",
            "bio",
            "headline",
            "situation",
            "task",
            "action",
            "result",
        ),
        "Resume & Career Content",
        "analysis_delete",
        "Candidate-authored resume, code, story, or interview content.",
    ),
    (
        ("linkedin_url", "github_url", "portfolio_url", "website_url"),
        "Social / Portfolio Link",
        "account_delete",
        "External professional or portfolio URL.",
    ),
    (
        ("college", "department", "cgpa", "grade_value", "grad_year", "graduation_year", "backlogs", "skills_json", "target_role", "target_company"),
        "Academic & Career Profile",
        "account_delete",
        "Candidate academic or placement preference attribute.",
    ),
    (
        ("user_agent", "client_label", "device"),
        "Device Metadata",
        "ephemeral_token",
        "Client browser or device metadata.",
    ),
]


def extract_ddl_statements_from_source(source_text: str) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]]]:
    """
    Extracts static `CREATE TABLE` (with balanced parentheses) and `ALTER TABLE ... ADD COLUMN`
    SQL snippets from AST string constants in a Python module.
    """
    create_stmts: List[Tuple[str, str]] = []
    alter_stmts: List[Tuple[str, str]] = []

    try:
        tree = ast.parse(source_text)
    except SyntaxError:
        return create_stmts, alter_stmts

    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        text = node.value
        upper = text.upper()

        if "CREATE TABLE" in upper:
            for match in _CREATE_TABLE_RE.finditer(text):
                start = match.start()
                depth = 0
                end: Optional[int] = None
                for pos in range(match.end() - 1, len(text)):
                    ch = text[pos]
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            end = pos + 1
                            break
                if end is not None:
                    ddl = text[start:end]
                    if "{" not in ddl:
                        create_stmts.append((match.group(1), ddl))

        if "ALTER TABLE" in upper and "ADD COLUMN" in upper:
            for match in _ALTER_COL_RE.finditer(text):
                stmt = match.group(0).strip().rstrip(";")
                if "{" not in stmt:
                    alter_stmts.append((match.group(1), stmt))

    return create_stmts, alter_stmts


def introspect_schema(project_root: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """
    Runs repository migrations and executes service DDL statements inside a temporary
    SQLite database, returning complete metadata for every table and column.
    """
    root = Path(project_root or PROJECT_ROOT)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    import config
    from db.migrations import run_migrations

    create_pool: List[Tuple[str, str]] = []
    alter_pool: List[Tuple[str, str]] = []
    for pkg in ("db", "utils"):
        pkg_dir = root / pkg
        if not pkg_dir.exists():
            continue
        for py in sorted(pkg_dir.rglob("*.py")):
            src = py.read_text(encoding="utf-8", errors="ignore")
            creates, alters = extract_ddl_statements_from_source(src)
            create_pool.extend(creates)
            alter_pool.extend(alters)

    schema: Dict[str, Dict[str, Any]] = {}
    with tempfile.TemporaryDirectory() as td:
        db_file = str(Path(td) / "data_dictionary_introspect.db")
        prev_db_path = getattr(config, "DATABASE_PATH", None)
        prev_db_url = os.environ.get("DATABASE_URL")
        try:
            os.environ.pop("DATABASE_URL", None)
            config.DATABASE_PATH = db_file
            run_migrations(db_file)

            conn = sqlite3.connect(db_file)
            try:
                existing_tables = {
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                    ).fetchall()
                }
                for tbl_name, ddl in create_pool:
                    if tbl_name not in existing_tables:
                        try:
                            conn.execute(ddl)
                            existing_tables.add(tbl_name)
                        except sqlite3.Error:
                            pass

                for tbl_name, alter_sql in alter_pool:
                    if tbl_name in existing_tables:
                        try:
                            conn.execute(alter_sql)
                        except sqlite3.Error:
                            pass

                conn.commit()
                all_tables = sorted(
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                    ).fetchall()
                )
                for tbl in all_tables:
                    cols_raw = conn.execute(f'PRAGMA table_info("{tbl}")').fetchall()
                    fks_raw = conn.execute(f'PRAGMA foreign_key_list("{tbl}")').fetchall()
                    fk_map = {fk[3]: f"{fk[2]}.{fk[4]}" for fk in fks_raw}
                    columns = [
                        {
                            "name": str(c[1]),
                            "type": str(c[2] or "TEXT"),
                            "nullable": not bool(c[3]),
                            "default": None if c[4] is None else str(c[4]),
                            "pk": bool(c[5]),
                            "foreign_key": fk_map.get(str(c[1])),
                        }
                        for c in cols_raw
                    ]
                    schema[tbl] = {"columns": columns}
            finally:
                conn.close()
        finally:
            if prev_db_path is not None:
                config.DATABASE_PATH = prev_db_path
            if prev_db_url is not None:
                os.environ["DATABASE_URL"] = prev_db_url

    return schema


def _classify_column(
    table_name: str,
    col: Dict[str, Any],
    annotations: Dict[str, Any],
) -> Dict[str, Any]:
    col_name = col["name"]
    full_key = f"{table_name}.{col_name}"
    table_meta = (annotations.get("tables") or {}).get(table_name, {})
    col_meta = (annotations.get("columns") or {}).get(full_key, {})

    default_ret = table_meta.get("default_retention")
    is_system_table = default_ret in ("system_telemetry", "catalog_reference")

    if col_meta:
        is_pii = bool(col_meta.get("personal_data", False))
        pii_cat = col_meta.get("pii_category") or ("Personal Data" if is_pii else "None")
        ret_ref = col_meta.get("retention_ref") or default_ret or "account_delete"
        desc = col_meta.get("description") or f"Column `{col_name}` on `{table_name}`."
    else:
        col_low = col_name.lower()
        is_pii = False
        pii_cat = "None"
        ret_ref = default_ret or "catalog_reference"
        desc = ""

        # Skip generic 'name'/'code' tagging inside catalog/system tables like cohort_benchmarks or feature_flags
        for keywords, cat, rule_ret, rule_desc in _PII_COLUMN_RULES:
            if is_system_table and col_low in ("name", "code"):
                continue
            if col_low in keywords or any(col_low.endswith(f"_{kw}") for kw in keywords if len(kw) > 4):
                is_pii = True
                pii_cat = cat
                ret_ref = default_ret or rule_ret
                desc = rule_desc
                break

        if not desc:
            if col.get("pk"):
                desc = f"Primary key for `{table_name}`."
            elif col.get("foreign_key"):
                desc = f"References `{col['foreign_key']}`."
            elif col_low in ("created_at", "updated_at", "timestamp", "applied_at"):
                desc = "UTC timestamp recording when the row was created or updated."
            else:
                desc = f"`{col_name}` field stored on `{table_name}`."

    return {
        **col,
        "personal_data": is_pii,
        "pii_category": pii_cat,
        "retention_ref": ret_ref if is_pii else (default_ret or "catalog_reference"),
        "description": desc,
    }


def annotate_schema(
    schema: Dict[str, Dict[str, Any]],
    annotations: Dict[str, Any],
) -> Dict[str, Any]:
    """Enriches introspected schema tables/columns with descriptions and PII markings."""
    annotated_tables: Dict[str, Dict[str, Any]] = {}
    total_cols = 0
    pii_cols = 0
    pii_tables = 0

    for tbl_name in sorted(schema.keys()):
        raw_cols = schema[tbl_name]["columns"]
        table_meta = (annotations.get("tables") or {}).get(tbl_name, {})
        enriched_cols = [_classify_column(tbl_name, c, annotations) for c in raw_cols]
        table_has_pii = any(c["personal_data"] for c in enriched_cols)

        total_cols += len(enriched_cols)
        pii_cols += sum(1 for c in enriched_cols if c["personal_data"])
        if table_has_pii:
            pii_tables += 1

        annotated_tables[tbl_name] = {
            "name": tbl_name,
            "description": table_meta.get("description") or f"Stores `{tbl_name}` records.",
            "has_personal_data": table_has_pii,
            "columns": enriched_cols,
        }

    return {
        "table_count": len(annotated_tables),
        "column_count": total_cols,
        "personal_data_columns_count": pii_cols,
        "personal_data_tables_count": pii_tables,
        "tables": annotated_tables,
    }


def _escape_md_cell(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def render_data_dictionary_markdown(
    annotated: Dict[str, Any],
    annotations: Dict[str, Any],
) -> str:
    """Renders deterministic Markdown documentation from the annotated database schema."""
    ret_paths = annotations.get("retention_deletion_paths") or {}
    lines: List[str] = [
        "# Database Data Dictionary",
        "",
        "> **Auto-generated from database migrations, service schemas, and "
        "[data/data_dictionary_annotations.json](../data/data_dictionary_annotations.json).**  ",
        "> Regenerate after any schema change with `python scripts/generate_data_dictionary.py` "
        "or verify freshness in CI via `python scripts/generate_data_dictionary.py --check`.",
        "",
        "## Overview",
        "",
        f"- **Total Tables**: {annotated['table_count']}",
        f"- **Total Columns**: {annotated['column_count']}",
        f"- **Personal Data Columns Marked (`PII`)**: {annotated['personal_data_columns_count']} "
        f"across {annotated['personal_data_tables_count']} tables",
        "",
        "## Personal Data Retention & Deletion Paths",
        "",
        "Columns marked **Yes** under `Personal Data` are governed by the following retention and deletion workflows:",
        "",
        "| Retention Key | Policy / Path | Enforcement & Code Reference |",
        "|---|---|---|",
    ]

    for key in sorted(ret_paths.keys()):
        entry = ret_paths[key]
        lines.append(
            f"| [`{key}`](#personal-data-retention--deletion-paths) | "
            f"**{_escape_md_cell(entry.get('label', key))}** | "
            f"{_escape_md_cell(entry.get('mechanism', ''))} |"
        )

    lines.extend([
        "",
        "## Tables Index",
        "",
    ])

    for tbl_name, tbl in annotated["tables"].items():
        pii_badge = " *(contains personal data)*" if tbl["has_personal_data"] else ""
        lines.append(f"- [`{tbl_name}`](#{tbl_name}){pii_badge}")

    lines.append("")

    for tbl_name, tbl in annotated["tables"].items():
        lines.extend([
            f"## {tbl_name}",
            "",
            tbl["description"],
            "",
            "| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |",
            "|---|---|:---:|---|:---:|:---:|---|---|",
        ])

        for col in tbl["columns"]:
            nullable_str = "YES" if col["nullable"] else "NO"
            pk_str = "YES" if col["pk"] else ""
            default_str = f"`{_escape_md_cell(col['default'])}`" if col["default"] is not None else "—"
            if col["personal_data"]:
                pii_str = f"**Yes** ({_escape_md_cell(col['pii_category'])})"
                ret_key = col["retention_ref"]
                ret_label = (ret_paths.get(ret_key) or {}).get("label", ret_key)
                ret_str = f"[{_escape_md_cell(ret_label)}](#personal-data-retention--deletion-paths)"
            else:
                pii_str = "No"
                ret_str = "—"

            lines.append(
                f"| `{col['name']}` | `{_escape_md_cell(col['type'])}` | {nullable_str} | "
                f"{default_str} | {pk_str} | {pii_str} | {ret_str} | {_escape_md_cell(col['description'])} |"
            )

        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def build_data_dictionary_markdown(
    project_root: Optional[Path] = None,
    annotations_path: Optional[Path] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Introspects the codebase schema and builds the rendered Data Dictionary Markdown."""
    ann_file = Path(annotations_path or DEFAULT_ANNOTATIONS_PATH)
    annotations = json.loads(ann_file.read_text(encoding="utf-8")) if ann_file.exists() else {}
    schema = introspect_schema(project_root=project_root)
    annotated = annotate_schema(schema, annotations)
    markdown = render_data_dictionary_markdown(annotated, annotations)
    return markdown, annotated


def check_data_dictionary_freshness(
    output_path: Optional[Path] = None,
    annotations_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
) -> Tuple[bool, str]:
    """Returns `(is_up_to_date, status_message)` comparing disk output against live schema."""
    target = Path(output_path or DEFAULT_OUTPUT_PATH)
    expected_md, annotated = build_data_dictionary_markdown(
        project_root=project_root,
        annotations_path=annotations_path,
    )

    if not target.exists():
        return False, f"Missing generated file: {target}. Run `python scripts/generate_data_dictionary.py`."

    actual_md = target.read_text(encoding="utf-8")
    if actual_md != expected_md:
        return False, (
            f"{target} is out of date with the current database schema or annotations "
            f"({annotated['table_count']} tables, {annotated['column_count']} columns). "
            "Run `python scripts/generate_data_dictionary.py` to update it."
        )

    return True, (
        f"{target} is up to date "
        f"({annotated['table_count']} tables, {annotated['column_count']} columns, "
        f"{annotated['personal_data_columns_count']} personal-data columns marked)."
    )


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint to generate or verify `docs/DATA_DICTIONARY.md`."""
    parser = argparse.ArgumentParser(description="Generate or check docs/DATA_DICTIONARY.md from DB schemas.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify docs/DATA_DICTIONARY.md matches the current schema without modifying it.",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT_PATH),
        help="Output markdown file path (default: docs/DATA_DICTIONARY.md).",
    )
    parser.add_argument(
        "--annotations",
        default=str(DEFAULT_ANNOTATIONS_PATH),
        help="Annotations JSON file path.",
    )
    args = parser.parse_args(argv)

    out_path = Path(args.output)
    ann_path = Path(args.annotations)

    if args.check:
        ok, message = check_data_dictionary_freshness(output_path=out_path, annotations_path=ann_path)
        print(message)
        return 0 if ok else 1

    markdown, annotated = build_data_dictionary_markdown(annotations_path=ann_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(markdown, encoding="utf-8")
    print(
        f"Generated {out_path} ({annotated['table_count']} tables, "
        f"{annotated['column_count']} columns, {annotated['personal_data_columns_count']} personal-data columns)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
