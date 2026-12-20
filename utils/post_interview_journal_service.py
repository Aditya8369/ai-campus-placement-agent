"""
Post-Interview & Rejection Reflection Journal Service (#2325).
==============================================================
Captures private structured post-interview and rejection retrospectives
(round type, remembered questions, what went well, what to improve), computes
monthly summaries counting repeated themes (with optional AI narrative summary),
and exports private entries cleanly as JSON or Markdown.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
import uuid
from collections import Counter
from datetime import date, datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

from db.connection import get_connection, transaction
from utils.input_validator import HTML_TAGS_REGEX

logger = logging.getLogger(__name__)

VALID_ROUND_TYPES: Tuple[str, ...] = (
    "Online Assessment",
    "Phone Screen",
    "Technical Round",
    "System Design",
    "HR / Behavioral",
    "Managerial",
    "Final / Bar Raiser",
    "Rejection Retrospective",
    "Other",
)

VALID_OUTCOMES: Tuple[str, ...] = (
    "completed",
    "passed",
    "rejected",
    "pending",
    "withdrawn",
)

MAX_COMPANY_LEN = 120
MAX_QUESTION_LEN = 300
MAX_QUESTIONS_COUNT = 15
MAX_REFLECTION_TEXT_LEN = 2000
MAX_THEMES_PER_ENTRY = 8

_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_ROUND_ALIASES: Dict[str, str] = {
    "oa": "Online Assessment",
    "online assessment": "Online Assessment",
    "coding round": "Online Assessment",
    "phone screen": "Phone Screen",
    "screening": "Phone Screen",
    "technical": "Technical Round",
    "technical round": "Technical Round",
    "tech": "Technical Round",
    "dsa": "Technical Round",
    "system design": "System Design",
    "design": "System Design",
    "hr": "HR / Behavioral",
    "behavioral": "HR / Behavioral",
    "behavioural": "HR / Behavioral",
    "hr / behavioral": "HR / Behavioral",
    "managerial": "Managerial",
    "manager": "Managerial",
    "hm": "Managerial",
    "final": "Final / Bar Raiser",
    "bar raiser": "Final / Bar Raiser",
    "final / bar raiser": "Final / Bar Raiser",
    "rejection": "Rejection Retrospective",
    "rejection retrospective": "Rejection Retrospective",
    "other": "Other",
}

_THEME_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "Time Management & Pacing",
        re.compile(r"\b(time management|ran out of time|time pressure|pacing|too slow|unfinished|timeout|rushed)\b", re.I),
    ),
    (
        "Edge Cases & Boundary Checks",
        re.compile(r"\b(edge cases?|corner cases?|boundary|null checks?|empty inputs?|off[- ]by[- ]ones?|overflows?)\b", re.I),
    ),
    (
        "Dynamic Programming",
        re.compile(r"\b(dynamic programming|dp|memoization|tabulation|state transition|knapsack)\b", re.I),
    ),
    (
        "Data Structures & Algorithms",
        re.compile(r"\b(tree|trees|graph|graphs|bfs|dfs|heap|trie|binary search|sliding window|two pointers|recursion|linked list|sorting)\b", re.I),
    ),
    (
        "Complexity & Optimization",
        re.compile(r"\b(time complexity|space complexity|big[- ]o|brute force|optimi[sz]e|optimi[sz]ation|tle)\b", re.I),
    ),
    (
        "System Design & Scalability",
        re.compile(r"\b(system design|scalab|caching|cache|load balanc|sharding|queue|kafka|rate limit|microservice|throughput|latency)\b", re.I),
    ),
    (
        "SQL & Database Modeling",
        re.compile(r"\b(sql|database|join|joins|index|indexing|schema|normali[sz]ation|transaction|acid|query)\b", re.I),
    ),
    (
        "Communication & Clarity",
        re.compile(r"\b(communicat|think aloud|explain|articulate|rambl|clarity|structured explanation|concise)\b", re.I),
    ),
    (
        "STAR Storytelling & Behavioural Fit",
        re.compile(r"\b(star|ownership|conflict|leadership|behavioral|behavioural|story|follow[- ]up|weakness)\b", re.I),
    ),
    (
        "Code Quality & Testing",
        re.compile(r"\b(clean code|refactor|modular|test cases|unit test|dry run|trace|bug|debugging)\b", re.I),
    ),
    (
        "Core CS & APIs",
        re.compile(r"\b(concurrency|thread|deadlock|operating system|networking|http|rest|api|auth|jwt|oop)\b", re.I),
    ),
)


class JournalValidationError(ValueError):
    """Raised when a post-interview journal entry fails validation."""


def ensure_post_interview_journal_schema(conn: Optional[sqlite3.Connection] = None) -> None:
    """Idempotently creates ``post_interview_journal_entries`` table and index."""
    if conn is None:
        with get_connection() as managed_conn:
            ensure_post_interview_journal_schema(managed_conn)
        return

    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS post_interview_journal_entries (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            company_name TEXT NOT NULL DEFAULT '',
            round_type TEXT NOT NULL,
            outcome TEXT NOT NULL DEFAULT 'completed',
            interview_date TEXT NOT NULL,
            entry_month TEXT NOT NULL,
            questions_remembered_json TEXT NOT NULL DEFAULT '[]',
            what_went_well TEXT NOT NULL,
            what_to_improve TEXT NOT NULL,
            themes_json TEXT NOT NULL DEFAULT '[]',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_pi_journal_student_month "
        "ON post_interview_journal_entries(student_id, entry_month DESC, interview_date DESC)"
    )
    conn.commit()


def _sanitize_clean_text(value: Any, max_len: int, field_label: str, *, required: bool = False) -> str:
    text = HTML_TAGS_REGEX.sub(" ", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    if required and not text:
        raise JournalValidationError(f"{field_label} is required.")
    if len(text) > max_len:
        raise JournalValidationError(f"{field_label} must be at most {max_len} characters.")
    return text


def normalize_round_type(raw_value: Any) -> str:
    cleaned = re.sub(r"\s+", " ", str(raw_value or "")).strip()
    if not cleaned:
        raise JournalValidationError("round_type is required.")
    alias = _ROUND_ALIASES.get(cleaned.lower())
    if alias:
        return alias
    for valid in VALID_ROUND_TYPES:
        if cleaned.lower() == valid.lower():
            return valid
    if len(cleaned) > 80:
        raise JournalValidationError("round_type must be at most 80 characters.")
    return cleaned


def normalize_outcome(raw_value: Any) -> str:
    cleaned = str(raw_value or "completed").strip().lower()
    if cleaned not in VALID_OUTCOMES:
        raise JournalValidationError(
            f"Invalid outcome '{raw_value}'. Must be one of: {', '.join(VALID_OUTCOMES)}."
        )
    return cleaned


def parse_interview_date(raw_date: Any) -> Tuple[str, str]:
    """Validates and normalizes `interview_date` (`YYYY-MM-DD`) and returns `(date_iso, month_iso)`."""
    if raw_date is None or str(raw_date).strip() == "":
        today = datetime.now(timezone.utc).date()
        iso = today.isoformat()
        return iso, iso[:7]
    if isinstance(raw_date, datetime):
        iso = raw_date.date().isoformat()
        return iso, iso[:7]
    if isinstance(raw_date, date):
        iso = raw_date.isoformat()
        return iso, iso[:7]
    raw_str = str(raw_date).strip()
    candidate = raw_str[:10] if len(raw_str) >= 10 else raw_str
    if not _DATE_RE.match(candidate):
        raise JournalValidationError(f"Invalid interview_date '{raw_str}'. Expected YYYY-MM-DD.")
    try:
        parsed = date.fromisoformat(candidate)
    except ValueError as exc:
        raise JournalValidationError(f"Invalid interview_date '{raw_str}'.") from exc
    iso = parsed.isoformat()
    return iso, iso[:7]


def normalize_month(raw_month: Optional[str]) -> Optional[str]:
    if raw_month is None or str(raw_month).strip() == "":
        return None
    cleaned = str(raw_month).strip()
    if not _MONTH_RE.match(cleaned):
        raise JournalValidationError(f"Invalid month '{raw_month}'. Expected YYYY-MM format.")
    return cleaned


def normalize_questions_remembered(raw_questions: Any) -> List[str]:
    """Accepts a list or newline/semicolon-separated string of remembered questions."""
    if raw_questions is None:
        return []
    if isinstance(raw_questions, str):
        items: Iterable[Any] = [line for line in re.split(r"[\r\n;]+", raw_questions)]
    elif isinstance(raw_questions, (list, tuple)):
        items = raw_questions
    else:
        raise JournalValidationError("questions_remembered must be a list or multiline string.")

    cleaned_list: List[str] = []
    seen_lower = set()
    for item in items:
        q = _sanitize_clean_text(item, MAX_QUESTION_LEN, "Remembered question", required=False)
        if not q:
            continue
        key = q.lower()
        if key in seen_lower:
            continue
        seen_lower.add(key)
        cleaned_list.append(q)
        if len(cleaned_list) >= MAX_QUESTIONS_COUNT:
            break
    return cleaned_list


def extract_entry_themes(
    *,
    what_to_improve: str,
    what_went_well: str = "",
    questions_remembered: Optional[List[str]] = None,
    explicit_themes: Optional[Any] = None,
) -> List[str]:
    """
    Extracts normalized recurring themes for simple monthly counting.
    Combines optional explicit user tags with deterministic pattern matching.
    """
    found: List[str] = []
    seen_lower: set = set()

    def _add(label: str) -> None:
        norm = re.sub(r"\s+", " ", label).strip()
        if not norm:
            return
        low = norm.lower()
        if low in seen_lower or len(found) >= MAX_THEMES_PER_ENTRY:
            return
        seen_lower.add(low)
        found.append(norm)

    if explicit_themes:
        raw_iter = (
            re.split(r"[,;\r\n]+", explicit_themes)
            if isinstance(explicit_themes, str)
            else explicit_themes
            if isinstance(explicit_themes, (list, tuple))
            else []
        )
        for tag in raw_iter:
            clean_tag = _sanitize_clean_text(tag, 60, "Theme tag", required=False)
            if clean_tag:
                _add(clean_tag)

    corpus = " \n ".join(
        [what_to_improve or "", " ".join(questions_remembered or []), what_went_well or ""]
    )
    for canonical_name, pattern in _THEME_PATTERNS:
        if pattern.search(corpus):
            _add(canonical_name)

    return found


def _row_to_entry(row: Any) -> Dict[str, Any]:
    rec = dict(row)
    try:
        questions = json.loads(rec.get("questions_remembered_json") or "[]")
    except Exception:
        questions = []
    if not isinstance(questions, list):
        questions = []

    try:
        themes = json.loads(rec.get("themes_json") or "[]")
    except Exception:
        themes = []
    if not isinstance(themes, list):
        themes = []

    return {
        "id": str(rec["id"]),
        "student_id": str(rec["student_id"]),
        "company_name": str(rec.get("company_name") or ""),
        "round_type": str(rec.get("round_type") or "Technical Round"),
        "outcome": str(rec.get("outcome") or "completed"),
        "interview_date": str(rec.get("interview_date") or ""),
        "entry_month": str(rec.get("entry_month") or ""),
        "questions_remembered": [str(q) for q in questions if str(q).strip()],
        "what_went_well": str(rec.get("what_went_well") or ""),
        "what_to_improve": str(rec.get("what_to_improve") or ""),
        "themes": [str(t) for t in themes if str(t).strip()],
        "created_at": str(rec.get("created_at") or ""),
        "updated_at": str(rec.get("updated_at") or ""),
    }


def save_journal_entry(
    *,
    student_id: str,
    round_type: Any,
    questions_remembered: Any = None,
    what_went_well: Any = "",
    what_to_improve: Any = "",
    company_name: Any = "",
    outcome: Any = "completed",
    interview_date: Any = None,
    themes: Any = None,
    entry_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Saves or updates a private post-interview / rejection journal entry."""
    sid = str(student_id or "").strip()
    if not sid:
        raise JournalValidationError("student_id is required.")

    clean_company = _sanitize_clean_text(company_name, MAX_COMPANY_LEN, "company_name", required=False)
    clean_round = normalize_round_type(round_type)
    clean_outcome = normalize_outcome(outcome)
    date_iso, month_iso = parse_interview_date(interview_date)
    clean_questions = normalize_questions_remembered(questions_remembered)
    clean_well = _sanitize_clean_text(
        what_went_well,
        MAX_REFLECTION_TEXT_LEN,
        "what_went_well",
        required=True,
    )
    clean_improve = _sanitize_clean_text(
        what_to_improve,
        MAX_REFLECTION_TEXT_LEN,
        "what_to_improve",
        required=True,
    )
    extracted_themes = extract_entry_themes(
        what_to_improve=clean_improve,
        what_went_well=clean_well,
        questions_remembered=clean_questions,
        explicit_themes=themes,
    )

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with transaction(db_path) as cursor:
        ensure_post_interview_journal_schema(cursor.connection)
        if entry_id:
            cursor.execute(
                "SELECT * FROM post_interview_journal_entries WHERE id = ?",
                (str(entry_id).strip(),),
            )
            existing = cursor.fetchone()
            if not existing:
                raise LookupError("Journal entry not found.")
            if str(existing["student_id"]) != sid:
                raise PermissionError("Only the owner can edit this journal entry.")
            target_id = str(existing["id"])
            cursor.execute(
                """
                UPDATE post_interview_journal_entries
                SET company_name = ?,
                    round_type = ?,
                    outcome = ?,
                    interview_date = ?,
                    entry_month = ?,
                    questions_remembered_json = ?,
                    what_went_well = ?,
                    what_to_improve = ?,
                    themes_json = ?,
                    updated_at = ?
                WHERE id = ? AND student_id = ?
                """,
                (
                    clean_company,
                    clean_round,
                    clean_outcome,
                    date_iso,
                    month_iso,
                    json.dumps(clean_questions, ensure_ascii=False),
                    clean_well,
                    clean_improve,
                    json.dumps(extracted_themes, ensure_ascii=False),
                    now_iso,
                    target_id,
                    sid,
                ),
            )
        else:
            target_id = f"pij_{uuid.uuid4().hex[:12]}"
            cursor.execute(
                """
                INSERT INTO post_interview_journal_entries (
                    id, student_id, company_name, round_type, outcome,
                    interview_date, entry_month, questions_remembered_json,
                    what_went_well, what_to_improve, themes_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    target_id,
                    sid,
                    clean_company,
                    clean_round,
                    clean_outcome,
                    date_iso,
                    month_iso,
                    json.dumps(clean_questions, ensure_ascii=False),
                    clean_well,
                    clean_improve,
                    json.dumps(extracted_themes, ensure_ascii=False),
                    now_iso,
                    now_iso,
                ),
            )

        cursor.execute(
            "SELECT * FROM post_interview_journal_entries WHERE id = ?",
            (target_id,),
        )
        return _row_to_entry(cursor.fetchone())


def get_journal_entry(
    student_id: str,
    entry_id: str,
    *,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetches a single journal entry strictly verifying ownership."""
    sid = str(student_id or "").strip()
    with get_connection(db_path) as conn:
        ensure_post_interview_journal_schema(conn)
        row = conn.execute(
            "SELECT * FROM post_interview_journal_entries WHERE id = ?",
            (str(entry_id or "").strip(),),
        ).fetchone()
        if not row:
            raise LookupError("Journal entry not found.")
        if str(row["student_id"]) != sid:
            raise PermissionError("Only the owner can view this journal entry.")
        return _row_to_entry(row)


def delete_journal_entry(
    student_id: str,
    entry_id: str,
    *,
    db_path: Optional[str] = None,
) -> bool:
    """Deletes a journal entry strictly verifying ownership."""
    sid = str(student_id or "").strip()
    with transaction(db_path) as cursor:
        ensure_post_interview_journal_schema(cursor.connection)
        row = cursor.execute(
            "SELECT id, student_id FROM post_interview_journal_entries WHERE id = ?",
            (str(entry_id or "").strip(),),
        ).fetchone()
        if not row:
            raise LookupError("Journal entry not found.")
        if str(row["student_id"]) != sid:
            raise PermissionError("Only the owner can delete this journal entry.")
        cursor.execute(
            "DELETE FROM post_interview_journal_entries WHERE id = ? AND student_id = ?",
            (str(row["id"]), sid),
        )
        return cursor.rowcount > 0


def list_journal_entries(
    student_id: str,
    *,
    month: Optional[str] = None,
    round_type: Optional[str] = None,
    outcome: Optional[str] = None,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Lists owner-private journal entries ordered most recent first."""
    sid = str(student_id or "").strip()
    if not sid:
        return []

    clean_month = normalize_month(month)
    clauses = ["student_id = ?"]
    params: List[Any] = [sid]
    if clean_month:
        clauses.append("entry_month = ?")
        params.append(clean_month)
    if round_type and str(round_type).strip():
        clauses.append("LOWER(round_type) = LOWER(?)")
        params.append(str(round_type).strip())
    if outcome and str(outcome).strip():
        clauses.append("LOWER(outcome) = LOWER(?)")
        params.append(str(outcome).strip())

    where_sql = " AND ".join(clauses)
    with get_connection(db_path) as conn:
        ensure_post_interview_journal_schema(conn)
        rows = conn.execute(
            f"""
            SELECT * FROM post_interview_journal_entries
            WHERE {where_sql}
            ORDER BY interview_date DESC, updated_at DESC, created_at DESC
            """,
            params,
        ).fetchall()
    return [_row_to_entry(r) for r in rows]


def _maybe_generate_ai_monthly_summary(
    *,
    month_label: str,
    entries: List[Dict[str, Any]],
    themes: List[Dict[str, Any]],
    round_counts: Dict[str, int],
    outcome_counts: Dict[str, int],
) -> Tuple[Optional[Dict[str, Any]], str]:
    """
    Optionally generates a concise AI-written monthly retrospective summary.
    Falls back cleanly (`(None, "unavailable")` or `("error")`) without failing the summary.
    """
    if not entries:
        return None, "skipped_empty"

    try:
        from utils.gemini import generate_json_response, is_ai_configured

        if not is_ai_configured():
            return None, "ai_not_configured"

        compact_themes = [f"{t['theme']} ({t['count']})" for t in themes[:8]]
        compact_notes = [
            {
                "round_type": e["round_type"],
                "outcome": e["outcome"],
                "went_well": e["what_went_well"][:240],
                "to_improve": e["what_to_improve"][:240],
            }
            for e in entries[:10]
        ]
        prompt = (
            f"Month: {month_label}\n"
            f"Total entries: {len(entries)}\n"
            f"Round counts: {json.dumps(round_counts)}\n"
            f"Outcome counts: {json.dumps(outcome_counts)}\n"
            f"Theme counts: {', '.join(compact_themes) or 'None'}\n"
            f"Anonymized reflection notes: {json.dumps(compact_notes, ensure_ascii=False)}\n\n"
            "Return JSON with keys: headline (str), recurring_patterns (list of str), action_plan (list of str)."
        )
        raw = generate_json_response(
            system_instruction=(
                "You are a supportive placement preparation coach. Summarize a candidate's monthly "
                "post-interview reflections strictly from the provided anonymized notes. Keep recommendations practical."
            ),
            prompt=prompt,
            feature="interview_journal_summary",
            max_attempts=1,
        )
        if not isinstance(raw, dict):
            return None, "invalid_response"

        headline = _sanitize_clean_text(raw.get("headline") or "", 240, "AI headline")
        patterns = [
            _sanitize_clean_text(p, 200, "Pattern")
            for p in (raw.get("recurring_patterns") or [])
            if _sanitize_clean_text(p, 200, "Pattern")
        ][:5]
        actions = [
            _sanitize_clean_text(a, 200, "Action")
            for a in (raw.get("action_plan") or [])
            if _sanitize_clean_text(a, 200, "Action")
        ][:5]

        if not (headline or patterns or actions):
            return None, "empty_ai_summary"

        return {
            "headline": headline or f"{month_label} Reflection Takeaways",
            "recurring_patterns": patterns,
            "action_plan": actions,
        }, "generated"
    except Exception as exc:
        logger.warning("Optional AI monthly journal summary failed gracefully: %s", exc)
        return None, "fallback"


def summarize_monthly_journal(
    student_id: str,
    *,
    month: Optional[str] = None,
    include_ai_summary: bool = False,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Aggregates repeated themes across a student's entries for ``month`` (defaulting
    to the latest recorded month or current UTC month) using simple counts, with an
    optional AI-written summary.
    """
    sid = str(student_id or "").strip()
    requested_month = normalize_month(month)

    all_entries = list_journal_entries(sid, db_path=db_path)
    available_months = sorted({e["entry_month"] for e in all_entries if e["entry_month"]}, reverse=True)

    target_month = requested_month
    if not target_month:
        target_month = (
            available_months[0]
            if available_months
            else datetime.now(timezone.utc).strftime("%Y-%m")
        )

    month_entries = [e for e in all_entries if e["entry_month"] == target_month]

    theme_counts: Counter[str] = Counter()
    theme_variants: Dict[str, Counter[str]] = {}
    theme_rounds: Dict[str, set] = {}
    round_counts: Counter[str] = Counter()
    outcome_counts: Counter[str] = Counter()
    questions_total = 0

    for entry in month_entries:
        round_counts[entry["round_type"]] += 1
        outcome_counts[entry["outcome"]] += 1
        questions_total += len(entry["questions_remembered"])

        seen_in_entry: set = set()
        for raw_theme in entry.get("themes") or []:
            cleaned = re.sub(r"\s+", " ", str(raw_theme or "")).strip()
            if not cleaned:
                continue
            key = cleaned.lower()
            if key in seen_in_entry:
                continue
            seen_in_entry.add(key)
            theme_counts[key] += 1
            theme_variants.setdefault(key, Counter())[cleaned] += 1
            theme_rounds.setdefault(key, set()).add(entry["round_type"])

    themes_summary = [
        {
            "theme": max(
                theme_variants[key].items(),
                key=lambda kv: (kv[1], kv[0] != kv[0].lower(), kv[0]),
            )[0],
            "normalized_theme": key,
            "count": count,
            "repeated": count >= 2,
            "round_types": sorted(theme_rounds[key]),
        }
        for key, count in sorted(theme_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    repeated_themes = [t for t in themes_summary if t["repeated"]]

    ai_summary = None
    ai_summary_status = "disabled"
    if include_ai_summary:
        ai_summary, ai_summary_status = _maybe_generate_ai_monthly_summary(
            month_label=target_month,
            entries=month_entries,
            themes=themes_summary,
            round_counts=dict(round_counts),
            outcome_counts=dict(outcome_counts),
        )

    return {
        "month": target_month,
        "available_months": available_months,
        "total_entries": len(month_entries),
        "total_questions_remembered": questions_total,
        "rejection_count": outcome_counts.get("rejected", 0),
        "round_type_counts": dict(round_counts),
        "outcome_counts": dict(outcome_counts),
        "themes": themes_summary,
        "repeated_themes": repeated_themes,
        "repeated_themes_count": len(repeated_themes),
        "entries": month_entries,
        "ai_summary": ai_summary,
        "ai_summary_status": ai_summary_status,
    }


def export_journal_payload(
    student_id: str,
    *,
    month: Optional[str] = None,
    include_ai_summary: bool = False,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Builds a private JSON-serializable export of the student's journal entries & monthly summary."""
    entries = list_journal_entries(student_id, month=month, db_path=db_path)
    summary = summarize_monthly_journal(
        student_id,
        month=month,
        include_ai_summary=include_ai_summary,
        db_path=db_path,
    )
    return {
        "export_version": "1.0",
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "privacy": "private_owner_only",
        "month_filter": normalize_month(month),
        "total_entries": len(entries),
        "monthly_summary": {
            "month": summary["month"],
            "total_entries": summary["total_entries"],
            "round_type_counts": summary["round_type_counts"],
            "outcome_counts": summary["outcome_counts"],
            "themes": summary["themes"],
            "repeated_themes": summary["repeated_themes"],
            "ai_summary": summary["ai_summary"],
        },
        "entries": entries,
    }


def export_journal_markdown(
    student_id: str,
    *,
    month: Optional[str] = None,
    db_path: Optional[str] = None,
) -> str:
    """Formats the student's private post-interview journal entries and monthly summary as Markdown."""
    payload = export_journal_payload(student_id, month=month, db_path=db_path)
    summary = payload["monthly_summary"]
    lines: List[str] = [
        "# Private Post-Interview Reflection Journal",
        f"Exported: {payload['exported_at']}",
        f"Summary Month: {summary['month']}",
        "",
        f"## Monthly Themes Summary ({summary['month']})",
        f"- Total entries: {summary['total_entries']}",
    ]
    if summary["themes"]:
        for t in summary["themes"]:
            tag = " (repeated)" if t["repeated"] else ""
            lines.append(f"- **{t['theme']}**: {t['count']}{tag}")
    else:
        lines.append("- No themes recorded for this month.")

    lines.append("")
    lines.append("## Journal Entries")
    if not payload["entries"]:
        lines.append("_No entries recorded yet._")
    else:
        for e in payload["entries"]:
            comp = f"{e['company_name']} — " if e["company_name"] else ""
            lines.extend(
                [
                    f"### {comp}{e['round_type']} ({e['interview_date']}, {e['outcome']})",
                    f"- **What went well:** {e['what_went_well']}",
                    f"- **What to improve:** {e['what_to_improve']}",
                ]
            )
            if e["questions_remembered"]:
                lines.append("- **Questions remembered:**")
                for q in e["questions_remembered"]:
                    lines.append(f"  - {q}")
            if e["themes"]:
                lines.append(f"- **Themes:** {', '.join(e['themes'])}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"
