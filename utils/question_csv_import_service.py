"""
Admin Bulk Interview Questions CSV Import Service (#2224)
=========================================================
Parses, validates, previews, and imports interview questions from CSV uploads.
Enforces file size and row count limits, validates required columns
(``question``, ``category``, ``difficulty``, ``company``), skips duplicates and
malformed/out-of-range rows with clear per-row reasons, and updates
``data/interview_questions.json`` only after confirmation.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_QUESTIONS_PATH = REPO_ROOT / "data" / "interview_questions.json"

MAX_QUESTION_CSV_BYTES = 1 * 1024 * 1024  # 1 MB limit
MAX_QUESTION_IMPORT_ROWS = 250
MIN_QUESTION_LENGTH = 10
MAX_QUESTION_LENGTH = 400
MAX_COMPANY_TAG_LENGTH = 80
MAX_TEXT_FIELD_LENGTH = 500

ALLOWED_CATEGORIES = ("hr", "technical", "behavioral", "projects")
ALLOWED_DIFFICULTIES = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}
REQUIRED_COLUMNS = ("question", "category", "difficulty", "company")


def _normalize_question_key(text: str) -> str:
    collapsed = re.sub(r"\s+", " ", str(text or "")).strip().lower()
    return re.sub(r"[?.!]+$", "", collapsed).strip()


def _neutralize_csv_cell(value: Any) -> str:
    s = str(value or "")
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


def _decode_csv_bytes(raw: bytes | str) -> Tuple[Optional[str], Optional[str]]:
    if isinstance(raw, bytes):
        if len(raw) > MAX_QUESTION_CSV_BYTES:
            return None, f"CSV file exceeds maximum size limit of {MAX_QUESTION_CSV_BYTES // (1024 * 1024)} MB."
        if not raw.strip():
            return None, "Uploaded CSV file is empty."
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            return None, "CSV file must be valid UTF-8 text."
    else:
        text = str(raw or "")
        if len(text.encode("utf-8")) > MAX_QUESTION_CSV_BYTES:
            return None, f"CSV content exceeds maximum size limit of {MAX_QUESTION_CSV_BYTES // (1024 * 1024)} MB."
        if not text.strip():
            return None, "No CSV content provided."
    return text, None


def _load_existing_questions(data_path: Path) -> List[Dict[str, Any]]:
    if not data_path.is_file():
        return []
    raw = json.loads(data_path.read_text(encoding="utf-8"))
    return raw if isinstance(raw, list) else []


def _split_multi_field(raw: Any, default: Optional[List[str]] = None, limit: int = 8) -> List[str]:
    text = str(raw or "").strip()
    if not text:
        return list(default or [])
    parts = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"[|;]+", text)]
    if len(parts) == 1 and "," in text:
        parts = [re.sub(r"\s+", " ", p).strip() for p in text.split(",")]
    clean = [p[:MAX_TEXT_FIELD_LENGTH] for p in parts if p]
    return clean[:limit]


def parse_and_preview_question_csv(
    csv_input: bytes | str,
    *,
    data_path: Optional[Path] = None,
    max_rows: int = MAX_QUESTION_IMPORT_ROWS,
) -> Dict[str, Any]:
    """
    Validate CSV headers, size/row limits, duplicates, and field constraints
    without writing to disk.
    """
    text, decode_err = _decode_csv_bytes(csv_input)
    if decode_err or text is None:
        return {"success": False, "error": decode_err or "Invalid CSV input."}

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return {"success": False, "error": "CSV file is missing a header row."}

    header_map: Dict[str, str] = {}
    for col in reader.fieldnames:
        if col is not None:
            norm = re.sub(r"\s+", "_", col.strip().lower())
            header_map[norm] = col

    # Accept company_tag or company_name alias for company
    has_company_col = any(alias in header_map for alias in ("company", "company_tag", "company_name"))
    missing_cols = [c for c in ("question", "category", "difficulty") if c not in header_map]
    if not has_company_col:
        missing_cols.append("company")
    if missing_cols:
        return {
            "success": False,
            "error": f"Missing required CSV column(s): {', '.join(missing_cols)}. Required: question, category, difficulty, company.",
        }

    existing_questions = _load_existing_questions(Path(data_path) if data_path else DEFAULT_QUESTIONS_PATH)
    existing_keys: Dict[str, str] = {}
    for q in existing_questions:
        k = _normalize_question_key(q.get("question", ""))
        if k:
            existing_keys[k] = str(q.get("id") or "existing")

    seen_in_csv: Dict[str, int] = {}
    valid_rows: List[Dict[str, Any]] = []
    skipped_rows: List[Dict[str, Any]] = []
    preview_rows: List[Dict[str, Any]] = []
    total_rows = 0

    def _get(row: Dict[str, Any], *aliases: str) -> str:
        for a in aliases:
            orig_col = header_map.get(a)
            if orig_col and orig_col in row and row[orig_col] is not None:
                return str(row[orig_col]).strip()
        return ""

    for idx, raw_row in enumerate(reader, start=2):
        # Skip completely empty trailing lines
        if not any(str(v or "").strip() for v in raw_row.values()):
            continue
        total_rows += 1
        if total_rows > max_rows:
            return {
                "success": False,
                "error": f"CSV exceeds maximum allowed row limit of {max_rows} rows.",
            }

        q_text = re.sub(r"\s+", " ", _get(raw_row, "question")).strip()
        cat_raw = _get(raw_row, "category").lower()
        diff_raw = _get(raw_row, "difficulty").lower()
        company_tag = re.sub(r"\s+", " ", _get(raw_row, "company", "company_tag", "company_name")).strip()

        reasons: List[str] = []
        status = "valid"

        if not q_text:
            reasons.append("Missing question text.")
        elif len(q_text) < MIN_QUESTION_LENGTH:
            reasons.append(f"Question text too short ({len(q_text)} chars; minimum {MIN_QUESTION_LENGTH}).")
        elif len(q_text) > MAX_QUESTION_LENGTH:
            reasons.append(f"Question text exceeds maximum length of {MAX_QUESTION_LENGTH} characters.")

        if cat_raw not in ALLOWED_CATEGORIES:
            reasons.append(f"Invalid category {cat_raw!r}; allowed: {', '.join(ALLOWED_CATEGORIES)}.")

        canonical_diff = ALLOWED_DIFFICULTIES.get(diff_raw)
        if not canonical_diff:
            reasons.append("Invalid difficulty; allowed: Easy, Medium, Hard.")

        if not company_tag:
            reasons.append("Missing company tag.")
        elif len(company_tag) > MAX_COMPANY_TAG_LENGTH:
            reasons.append(f"Company tag exceeds {MAX_COMPANY_TAG_LENGTH} characters.")

        if reasons:
            status = "invalid"
        else:
            norm_key = _normalize_question_key(q_text)
            if norm_key in existing_keys:
                status = "duplicate"
                reasons.append(f"Duplicate of existing question ({existing_keys[norm_key]}).")
            elif norm_key in seen_in_csv:
                status = "duplicate"
                reasons.append(f"Duplicate of CSV row {seen_in_csv[norm_key]}.")
            else:
                seen_in_csv[norm_key] = idx

        row_summary = {
            "row_number": idx,
            "status": status,
            "question": q_text,
            "category": cat_raw if cat_raw in ALLOWED_CATEGORIES else _get(raw_row, "category"),
            "difficulty": canonical_diff or _get(raw_row, "difficulty"),
            "company": company_tag,
            "reason": " ".join(reasons) if reasons else "Ready to import",
        }
        preview_rows.append(row_summary)

        if status == "valid":
            extra_tags = _split_multi_field(_get(raw_row, "tags"), default=[], limit=6)
            tags: List[str] = [company_tag]
            for tg in extra_tags:
                if tg.lower() != company_tag.lower():
                    tags.append(tg)

            roles = _split_multi_field(
                _get(raw_row, "roles"),
                default=["Software Engineer"],
                limit=6,
            )
            outline = _split_multi_field(
                _get(raw_row, "short_answer_outline", "outline"),
                default=[f"Frame a structured {cat_raw} response tailored for {company_tag}."],
                limit=5,
            )
            takeaway = (
                _get(raw_row, "key_takeaway", "takeaway")[:MAX_TEXT_FIELD_LENGTH]
                or f"Highlight concrete engineering impact relevant to {company_tag}."
            )

            valid_rows.append(
                {
                    "row_number": idx,
                    "question": q_text,
                    "category": cat_raw,
                    "difficulty": canonical_diff,
                    "company": company_tag,
                    "roles": roles,
                    "tags": tags,
                    "short_answer_outline": outline,
                    "key_takeaway": takeaway,
                }
            )
        else:
            skipped_rows.append(row_summary)

    if total_rows == 0:
        return {"success": False, "error": "CSV contains no data rows after header."}

    dup_count = sum(1 for r in skipped_rows if r["status"] == "duplicate")
    inv_count = sum(1 for r in skipped_rows if r["status"] == "invalid")

    return {
        "success": True,
        "total_rows": total_rows,
        "valid_count": len(valid_rows),
        "skipped_count": len(skipped_rows),
        "duplicate_count": dup_count,
        "invalid_count": inv_count,
        "valid_rows": valid_rows,
        "skipped_rows": skipped_rows,
        "preview_rows": preview_rows,
    }


def _next_question_id(category: str, existing_ids: set[str], counters: Dict[str, int]) -> str:
    prefix = f"q_{category}_"
    n = counters.get(category, 1)
    while True:
        candidate = f"{prefix}{n:03d}"
        if candidate not in existing_ids:
            existing_ids.add(candidate)
            counters[category] = n + 1
            return candidate
        n += 1


def apply_question_csv_import(
    csv_input: bytes | str,
    *,
    data_path: Optional[Path] = None,
    max_rows: int = MAX_QUESTION_IMPORT_ROWS,
) -> Dict[str, Any]:
    """
    Validate and append non-duplicate valid rows from CSV into ``interview_questions.json``
    atomically, skipping duplicates and malformed rows with reasons.
    """
    target_path = Path(data_path) if data_path else DEFAULT_QUESTIONS_PATH
    preview = parse_and_preview_question_csv(csv_input, data_path=target_path, max_rows=max_rows)
    if not preview.get("success"):
        return preview

    existing = _load_existing_questions(target_path)
    existing_ids = {str(q.get("id") or "") for q in existing}
    counters: Dict[str, int] = {}

    imported_items: List[Dict[str, Any]] = []
    for row in preview["valid_rows"]:
        qid = _next_question_id(row["category"], existing_ids, counters)
        item = {
            "id": qid,
            "question": row["question"],
            "category": row["category"],
            "difficulty": row["difficulty"],
            "company": row["company"],
            "roles": row["roles"],
            "tags": row["tags"],
            "short_answer_outline": row["short_answer_outline"],
            "key_takeaway": row["key_takeaway"],
        }
        existing.append(item)
        imported_items.append(item)

    if imported_items:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target_path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp_path, target_path)

        try:
            from utils.question_bank_service import question_bank_service
            if Path(question_bank_service.data_path).resolve() == target_path.resolve():
                question_bank_service.load_questions(force_reload=True)
        except Exception:
            pass

    return {
        "success": True,
        "imported_count": len(imported_items),
        "skipped_count": preview["skipped_count"],
        "duplicate_count": preview["duplicate_count"],
        "invalid_count": preview["invalid_count"],
        "imported_questions": imported_items,
        "skipped_rows": preview["skipped_rows"],
        "total_questions_in_bank": len(existing),
    }


def generate_question_import_template_csv() -> str:
    """Return a sample CSV template illustrating supported columns."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["question", "category", "difficulty", "company", "roles", "tags", "key_takeaway"]
    )
    rows = [
        [
            "Explain how consistent hashing reduces cache misses during node scaling.",
            "technical",
            "Medium",
            "Amazon",
            "Backend Developer|Software Engineer",
            "Distributed Systems|Caching",
            "Mention virtual nodes and minimal key movement when adding servers.",
        ],
        [
            "Describe a project trade-off where you chose simplicity over premature optimization.",
            "behavioral",
            "Easy",
            "Google",
            "Software Engineer",
            "Ownership|Architecture",
            "Quantify delivery speed vs later refactoring cost.",
        ],
    ]
    for row in rows:
        writer.writerow([_neutralize_csv_cell(cell) for cell in row])
    return buf.getvalue()
