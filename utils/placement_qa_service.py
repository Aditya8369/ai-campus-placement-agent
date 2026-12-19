"""
Peer Placement Q&A Forum & Moderation Integration Service (#2222).

Allows signed-in students to post placement doubts tagged with company, round,
and topic, answer classmates' questions, upvote posts (strictly once per user
per post), accept a best answer (question author only), filter by tag, sort by
newest or most voted, and report abusive/misleading posts to admin moderation.
"""

from __future__ import annotations

import logging
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from db.connection import get_connection, is_integrity_error
from utils.input_validator import HTML_TAGS_REGEX, ValidationError

logger = logging.getLogger(__name__)

MAX_QUESTION_TITLE_LEN = 160
MIN_QUESTION_TITLE_LEN = 5
MAX_QUESTION_BODY_LEN = 3000
MIN_QUESTION_BODY_LEN = 10
MAX_ANSWER_BODY_LEN = 3000
MIN_ANSWER_BODY_LEN = 3
MAX_TAG_LEN = 50
MAX_REPORT_REASON_LEN = 500
MIN_REPORT_REASON_LEN = 3
MAX_AUTHOR_LABEL_LEN = 60

ROUND_TAG_OPTIONS = (
    "OA / Coding",
    "Technical",
    "System Design",
    "HR",
    "GD",
    "Resume Shortlist",
    "General",
)

TOPIC_TAG_OPTIONS = (
    "DSA",
    "DBMS",
    "OS",
    "OOP",
    "Computer Networks",
    "System Design",
    "Projects",
    "Behavioral / STAR",
    "CTC / Offer",
    "Eligibility",
    "General",
)

VALID_SORT_OPTIONS = {
    "newest": "newest",
    "latest": "newest",
    "recent": "newest",
    "date_desc": "newest",
    "most_voted": "most_voted",
    "most-voted": "most_voted",
    "top": "most_voted",
    "votes": "most_voted",
    "upvotes": "most_voted",
}

_BLOCK_TAG_PATTERN = re.compile(
    r"<\s*(script|style|iframe|object|embed|svg)\b[^>]*>.*?<\s*/\s*\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
_UNSAFE_SCHEME_PATTERN = re.compile(
    r"\b(?:javascript|vbscript|data)\s*:",
    re.IGNORECASE,
)
_EVENT_HANDLER_PATTERN = re.compile(
    r"\bon[a-z]+\s*=",
    re.IGNORECASE,
)
_CONTROL_CHARS_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class DuplicateVoteError(ValidationError):
    """Raised when a user tries to upvote the same post more than once."""


class DuplicateReportError(ValidationError):
    """Raised when a user tries to report the same post more than once."""


def sanitize_qa_text(
    raw_value: Any,
    field_name: str,
    min_len: int,
    max_len: int,
    preserve_newlines: bool = False,
) -> str:
    """
    Sanitizes Q&A text inputs and enforces strict character bounds (#2222).

    Strips `<script>`/`<style>`/`<iframe>`/`<svg>` blocks, remaining HTML tags,
    inline JS event handler tokens, unsafe URI schemes (`javascript:`/`vbscript:`/`data:`),
    and control characters, while rejecting out-of-range inputs cleanly.
    """
    raw_text = "" if raw_value is None else str(raw_value)
    raw_trimmed = raw_text.strip()

    if len(raw_trimmed) > max_len:
        raise ValidationError(
            f"{field_name} cannot exceed {max_len} characters (got {len(raw_trimmed)}).",
            {field_name: f"Maximum length is {max_len} characters."},
        )

    cleaned = _CONTROL_CHARS_PATTERN.sub("", raw_trimmed)
    cleaned = _BLOCK_TAG_PATTERN.sub(" ", cleaned)
    cleaned = HTML_TAGS_REGEX.sub(" ", cleaned)
    cleaned = cleaned.replace("<", "").replace(">", "")
    cleaned = _UNSAFE_SCHEME_PATTERN.sub("", cleaned)
    cleaned = _EVENT_HANDLER_PATTERN.sub("", cleaned)

    if preserve_newlines:
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in cleaned.replace("\r\n", "\n").split("\n")]
        cleaned = "\n".join(lines).strip()
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    else:
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

    if len(cleaned) < min_len:
        raise ValidationError(
            f"{field_name} must be at least {min_len} characters after sanitization.",
            {field_name: f"Minimum length is {min_len} characters."},
        )

    if len(cleaned) > max_len:
        raise ValidationError(
            f"{field_name} cannot exceed {max_len} characters.",
            {field_name: f"Maximum length is {max_len} characters."},
        )

    return cleaned


def sanitize_qa_tag(raw_value: Any, field_name: str = "tag") -> str:
    """Sanitizes optional category tags (`company_tag`, `round_tag`, `topic_tag`)."""
    raw_text = "" if raw_value is None else str(raw_value).strip()
    if not raw_text:
        return ""
    if len(raw_text) > MAX_TAG_LEN:
        raise ValidationError(
            f"{field_name} cannot exceed {MAX_TAG_LEN} characters.",
            {field_name: f"Maximum tag length is {MAX_TAG_LEN} characters."},
        )
    cleaned = sanitize_qa_text(
        raw_text,
        field_name=field_name,
        min_len=1,
        max_len=MAX_TAG_LEN,
        preserve_newlines=False,
    )
    return cleaned


def sanitize_author_label(raw_value: Any, fallback: str = "Student") -> str:
    """Builds a safe non-PII author label with HTML stripped and length bounded."""
    raw_text = "" if raw_value is None else str(raw_value).strip()
    if not raw_text:
        return fallback
    cleaned = _CONTROL_CHARS_PATTERN.sub("", raw_text)
    cleaned = _BLOCK_TAG_PATTERN.sub(" ", cleaned)
    cleaned = HTML_TAGS_REGEX.sub(" ", cleaned)
    cleaned = cleaned.replace("<", "").replace(">", "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return fallback
    return cleaned[:MAX_AUTHOR_LABEL_LEN]


def normalize_sort_option(sort_by: Optional[str]) -> str:
    """Maps request sort aliases to canonical `'newest'` or `'most_voted'`."""
    key = (sort_by or "newest").strip().lower()
    return VALID_SORT_OPTIONS.get(key, "newest")


def ensure_placement_qa_schema(conn: Optional[sqlite3.Connection] = None) -> None:
    """Ensures Placement Q&A tables and indexes exist for clean standalone/isolated test usage."""
    if conn is None:
        with get_connection() as managed_conn:
            ensure_placement_qa_schema(managed_conn)
        return

    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS placement_qa_questions (
            id TEXT PRIMARY KEY,
            author_user_id TEXT NOT NULL,
            author_label TEXT NOT NULL DEFAULT 'Student',
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            company_tag TEXT NOT NULL DEFAULT '',
            round_tag TEXT NOT NULL DEFAULT '',
            topic_tag TEXT NOT NULL DEFAULT '',
            upvote_count INTEGER NOT NULL DEFAULT 0,
            answer_count INTEGER NOT NULL DEFAULT 0,
            accepted_answer_id TEXT,
            is_reported INTEGER NOT NULL DEFAULT 0,
            report_count INTEGER NOT NULL DEFAULT 0,
            moderation_status TEXT NOT NULL DEFAULT 'approved',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_qa_questions_created "
        "ON placement_qa_questions(moderation_status, created_at DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_qa_questions_votes "
        "ON placement_qa_questions(moderation_status, upvote_count DESC, created_at DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_qa_questions_tags "
        "ON placement_qa_questions(company_tag, round_tag, topic_tag)"
    )

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS placement_qa_answers (
            id TEXT PRIMARY KEY,
            question_id TEXT NOT NULL,
            author_user_id TEXT NOT NULL,
            author_label TEXT NOT NULL DEFAULT 'Peer',
            body TEXT NOT NULL,
            upvote_count INTEGER NOT NULL DEFAULT 0,
            is_accepted INTEGER NOT NULL DEFAULT 0,
            is_reported INTEGER NOT NULL DEFAULT 0,
            report_count INTEGER NOT NULL DEFAULT 0,
            moderation_status TEXT NOT NULL DEFAULT 'approved',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (question_id) REFERENCES placement_qa_questions(id) ON DELETE CASCADE
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_qa_answers_question "
        "ON placement_qa_answers(question_id, is_accepted DESC, upvote_count DESC, created_at ASC)"
    )

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS placement_qa_votes (
            id TEXT PRIMARY KEY,
            target_type TEXT NOT NULL,
            target_id TEXT NOT NULL,
            voter_user_id TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(target_type, target_id, voter_user_id)
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_qa_votes_target "
        "ON placement_qa_votes(target_type, target_id)"
    )

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS placement_qa_reports (
            id TEXT PRIMARY KEY,
            target_type TEXT NOT NULL,
            target_id TEXT NOT NULL,
            reporter_user_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            reviewed_by TEXT,
            reviewed_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(target_type, target_id, reporter_user_id)
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_qa_reports_status "
        "ON placement_qa_reports(status, created_at DESC)"
    )
    conn.commit()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _format_question_row(
    row: sqlite3.Row,
    current_user_id: Optional[str],
    voted_question_ids: set[str],
    reported_question_ids: set[str],
    answers: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    q_dict = dict(row)
    q_id = q_dict["id"]
    tags = [
        t
        for t in (
            (q_dict.get("company_tag") or "").strip(),
            (q_dict.get("round_tag") or "").strip(),
            (q_dict.get("topic_tag") or "").strip(),
        )
        if t
    ]
    author_uid = str(q_dict.get("author_user_id") or "")
    return {
        "id": q_id,
        "author_label": q_dict.get("author_label") or "Student",
        "title": q_dict["title"],
        "body": q_dict["body"],
        "company_tag": q_dict.get("company_tag") or "",
        "round_tag": q_dict.get("round_tag") or "",
        "topic_tag": q_dict.get("topic_tag") or "",
        "tags": tags,
        "upvote_count": int(q_dict.get("upvote_count") or 0),
        "answer_count": int(q_dict.get("answer_count") or 0),
        "accepted_answer_id": q_dict.get("accepted_answer_id"),
        "has_accepted_answer": bool(q_dict.get("accepted_answer_id")),
        "is_reported": bool(q_dict.get("is_reported")),
        "report_count": int(q_dict.get("report_count") or 0),
        "moderation_status": q_dict.get("moderation_status") or "approved",
        "is_asker": bool(current_user_id and str(current_user_id) == author_uid),
        "user_has_voted": q_id in voted_question_ids,
        "user_has_reported": q_id in reported_question_ids,
        "created_at": q_dict.get("created_at"),
        "updated_at": q_dict.get("updated_at"),
        "answers": answers if answers is not None else [],
    }


def _format_answer_row(
    row: sqlite3.Row,
    current_user_id: Optional[str],
    voted_answer_ids: set[str],
    reported_answer_ids: set[str],
) -> Dict[str, Any]:
    a_dict = dict(row)
    a_id = a_dict["id"]
    author_uid = str(a_dict.get("author_user_id") or "")
    return {
        "id": a_id,
        "question_id": a_dict["question_id"],
        "author_label": a_dict.get("author_label") or "Peer",
        "body": a_dict["body"],
        "upvote_count": int(a_dict.get("upvote_count") or 0),
        "is_accepted": bool(a_dict.get("is_accepted")),
        "is_reported": bool(a_dict.get("is_reported")),
        "report_count": int(a_dict.get("report_count") or 0),
        "moderation_status": a_dict.get("moderation_status") or "approved",
        "is_own_answer": bool(current_user_id and str(current_user_id) == author_uid),
        "user_has_voted": a_id in voted_answer_ids,
        "user_has_reported": a_id in reported_answer_ids,
        "created_at": a_dict.get("created_at"),
        "updated_at": a_dict.get("updated_at"),
    }


def create_question(
    author_user_id: str,
    author_label: str,
    title: str,
    body: str,
    company_tag: str = "",
    round_tag: str = "",
    topic_tag: str = "",
) -> Dict[str, Any]:
    """Creates a new sanitized placement question after validating field limits."""
    uid = str(author_user_id or "").strip()
    if not uid:
        raise ValidationError("Signed-in student account is required to post a question.")

    clean_title = sanitize_qa_text(
        title,
        field_name="title",
        min_len=MIN_QUESTION_TITLE_LEN,
        max_len=MAX_QUESTION_TITLE_LEN,
        preserve_newlines=False,
    )
    clean_body = sanitize_qa_text(
        body,
        field_name="body",
        min_len=MIN_QUESTION_BODY_LEN,
        max_len=MAX_QUESTION_BODY_LEN,
        preserve_newlines=True,
    )
    clean_company = sanitize_qa_tag(company_tag, field_name="company_tag")
    clean_round = sanitize_qa_tag(round_tag, field_name="round_tag")
    clean_topic = sanitize_qa_tag(topic_tag, field_name="topic_tag")
    safe_author = sanitize_author_label(author_label, fallback="Student")

    q_id = f"qaq-{uuid.uuid4().hex[:12]}"
    now = _utc_now_iso()

    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO placement_qa_questions (
                id, author_user_id, author_label, title, body,
                company_tag, round_tag, topic_tag,
                upvote_count, answer_count, accepted_answer_id,
                is_reported, report_count, moderation_status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, NULL, 0, 0, 'approved', ?, ?)
            """,
            (
                q_id,
                uid,
                safe_author,
                clean_title,
                clean_body,
                clean_company,
                clean_round,
                clean_topic,
                now,
                now,
            ),
        )
        conn.commit()
        cursor.execute("SELECT * FROM placement_qa_questions WHERE id = ?", (q_id,))
        row = cursor.fetchone()
        return _format_question_row(row, uid, set(), set(), answers=[])


def create_answer(
    question_id: str,
    author_user_id: str,
    author_label: str,
    body: str,
) -> Dict[str, Any]:
    """Adds a sanitized answer to an existing non-rejected placement question."""
    uid = str(author_user_id or "").strip()
    if not uid:
        raise ValidationError("Signed-in student account is required to post an answer.")

    q_id = (question_id or "").strip()
    if not q_id:
        raise ValidationError("question_id is required.")

    clean_body = sanitize_qa_text(
        body,
        field_name="body",
        min_len=MIN_ANSWER_BODY_LEN,
        max_len=MAX_ANSWER_BODY_LEN,
        preserve_newlines=True,
    )
    safe_author = sanitize_author_label(author_label, fallback="Peer")

    a_id = f"qaa-{uuid.uuid4().hex[:12]}"
    now = _utc_now_iso()

    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, moderation_status FROM placement_qa_questions WHERE id = ?",
            (q_id,),
        )
        q_row = cursor.fetchone()
        if not q_row or str(q_row["moderation_status"]).lower() == "rejected":
            raise KeyError(f"Question '{q_id}' not found.")

        cursor.execute(
            """
            INSERT INTO placement_qa_answers (
                id, question_id, author_user_id, author_label, body,
                upvote_count, is_accepted, is_reported, report_count,
                moderation_status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 0, 0, 0, 0, 'approved', ?, ?)
            """,
            (a_id, q_id, uid, safe_author, clean_body, now, now),
        )
        cursor.execute(
            "UPDATE placement_qa_questions SET answer_count = answer_count + 1, updated_at = ? WHERE id = ?",
            (now, q_id),
        )
        conn.commit()
        cursor.execute("SELECT * FROM placement_qa_answers WHERE id = ?", (a_id,))
        a_row = cursor.fetchone()
        return _format_answer_row(a_row, uid, set(), set())


def _load_user_engagement_sets(
    cursor: sqlite3.Cursor, current_user_id: Optional[str]
) -> tuple[set[str], set[str], set[str], set[str]]:
    if not current_user_id:
        return set(), set(), set(), set()

    uid = str(current_user_id)
    cursor.execute(
        "SELECT target_type, target_id FROM placement_qa_votes WHERE voter_user_id = ?",
        (uid,),
    )
    voted_q, voted_a = set(), set()
    for r in cursor.fetchall():
        if r["target_type"] == "question":
            voted_q.add(r["target_id"])
        elif r["target_type"] == "answer":
            voted_a.add(r["target_id"])

    cursor.execute(
        "SELECT target_type, target_id FROM placement_qa_reports WHERE reporter_user_id = ?",
        (uid,),
    )
    rep_q, rep_a = set(), set()
    for r in cursor.fetchall():
        if r["target_type"] == "question":
            rep_q.add(r["target_id"])
        elif r["target_type"] == "answer":
            rep_a.add(r["target_id"])

    return voted_q, voted_a, rep_q, rep_a


def list_questions(
    tag: str = "",
    company_tag: str = "",
    round_tag: str = "",
    topic_tag: str = "",
    search_query: str = "",
    sort_by: str = "newest",
    current_user_id: Optional[str] = None,
    include_answers: bool = True,
    limit: int = 50,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """Lists placement questions with tag/search filtering and deterministic sorting."""
    clean_tag = (tag or "").strip().lower()
    clean_company = (company_tag or "").strip().lower()
    clean_round = (round_tag or "").strip().lower()
    clean_topic = (topic_tag or "").strip().lower()
    clean_search = (search_query or "").strip().lower()
    canonical_sort = normalize_sort_option(sort_by)
    safe_limit = max(1, min(100, int(limit or 50)))
    safe_offset = max(0, int(offset or 0))

    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()

        clauses = ["moderation_status != 'rejected'"]
        params: List[Any] = []

        if clean_tag and clean_tag != "all":
            clauses.append(
                "(LOWER(company_tag) = ? OR LOWER(round_tag) = ? OR LOWER(topic_tag) = ?)"
            )
            params.extend([clean_tag, clean_tag, clean_tag])

        if clean_company and clean_company != "all":
            clauses.append("LOWER(company_tag) = ?")
            params.append(clean_company)

        if clean_round and clean_round != "all":
            clauses.append("LOWER(round_tag) = ?")
            params.append(clean_round)

        if clean_topic and clean_topic != "all":
            clauses.append("LOWER(topic_tag) = ?")
            params.append(clean_topic)

        if clean_search:
            like = f"%{clean_search}%"
            clauses.append(
                "(LOWER(title) LIKE ? OR LOWER(body) LIKE ? OR LOWER(company_tag) LIKE ? "
                "OR LOWER(round_tag) LIKE ? OR LOWER(topic_tag) LIKE ?)"
            )
            params.extend([like, like, like, like, like])

        where_sql = " AND ".join(clauses)
        if canonical_sort == "most_voted":
            order_clause = (
                "upvote_count DESC, (CASE WHEN accepted_answer_id IS NOT NULL THEN 1 ELSE 0 END) DESC, "
                "created_at DESC, id DESC"
            )
        else:
            order_clause = "created_at DESC, id DESC"

        query = (
            "SELECT * FROM placement_qa_questions WHERE "
            + where_sql
            + " ORDER BY "
            + order_clause
            + " LIMIT ? OFFSET ?"
        )
        params.extend([safe_limit, safe_offset])
        cursor.execute(query, params)
        q_rows = cursor.fetchall()

        voted_q, voted_a, rep_q, rep_a = _load_user_engagement_sets(cursor, current_user_id)

        answers_by_q: Dict[str, List[Dict[str, Any]]] = {}
        if include_answers and q_rows:
            q_ids = [r["id"] for r in q_rows]
            placeholders = ",".join("?" for _ in q_ids)
            ans_sql = (
                "SELECT * FROM placement_qa_answers WHERE question_id IN ("
                + placeholders
                + ") AND moderation_status != 'rejected' "
                "ORDER BY is_accepted DESC, upvote_count DESC, created_at ASC, id ASC"
            )
            cursor.execute(ans_sql, q_ids)
            for a_row in cursor.fetchall():
                formatted_a = _format_answer_row(a_row, current_user_id, voted_a, rep_a)
                answers_by_q.setdefault(a_row["question_id"], []).append(formatted_a)

        return [
            _format_question_row(
                q_row,
                current_user_id,
                voted_q,
                rep_q,
                answers=answers_by_q.get(q_row["id"], []),
            )
            for q_row in q_rows
        ]


def get_question_detail(
    question_id: str,
    current_user_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Fetches a single placement question with its answers sorted (accepted first, then upvotes)."""
    q_id = (question_id or "").strip()
    if not q_id:
        return None

    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM placement_qa_questions WHERE id = ? AND moderation_status != 'rejected'",
            (q_id,),
        )
        q_row = cursor.fetchone()
        if not q_row:
            return None

        voted_q, voted_a, rep_q, rep_a = _load_user_engagement_sets(cursor, current_user_id)
        cursor.execute(
            """
            SELECT * FROM placement_qa_answers
            WHERE question_id = ? AND moderation_status != 'rejected'
            ORDER BY is_accepted DESC, upvote_count DESC, created_at ASC, id ASC
            """,
            (q_id,),
        )
        answers = [
            _format_answer_row(a_row, current_user_id, voted_a, rep_a)
            for a_row in cursor.fetchall()
        ]
        return _format_question_row(q_row, current_user_id, voted_q, rep_q, answers=answers)


def upvote_post(target_type: str, target_id: str, voter_user_id: str) -> Dict[str, Any]:
    """
    Records a single upvote per user per post (`question` or `answer`).

    Raises `DuplicateVoteError` if the user has already voted on the same post.
    """
    t_type = (target_type or "").strip().lower()
    if t_type not in {"question", "answer"}:
        raise ValidationError("target_type must be 'question' or 'answer'.")

    t_id = (target_id or "").strip()
    uid = str(voter_user_id or "").strip()
    if not uid:
        raise ValidationError("Signed-in student account is required to upvote.")
    if not t_id:
        raise ValidationError("target_id is required.")

    vote_id = f"qav-{uuid.uuid4().hex[:12]}"
    now = _utc_now_iso()

    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()

        if t_type == "question":
            cursor.execute(
                "SELECT id, upvote_count, moderation_status FROM placement_qa_questions WHERE id = ?",
                (t_id,),
            )
        else:
            cursor.execute(
                "SELECT id, upvote_count, moderation_status FROM placement_qa_answers WHERE id = ?",
                (t_id,),
            )

        target_row = cursor.fetchone()
        if not target_row or str(target_row["moderation_status"]).lower() == "rejected":
            raise KeyError(f"{t_type.title()} '{t_id}' not found.")

        cursor.execute(
            """
            SELECT id FROM placement_qa_votes
            WHERE target_type = ? AND target_id = ? AND voter_user_id = ?
            """,
            (t_type, t_id, uid),
        )
        if cursor.fetchone():
            raise DuplicateVoteError(
                "You have already upvoted this post.",
                {"vote": "Duplicate upvote is not allowed."},
            )

        try:
            cursor.execute(
                """
                INSERT INTO placement_qa_votes (id, target_type, target_id, voter_user_id, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (vote_id, t_type, t_id, uid, now),
            )
        except Exception as exc:
            if is_integrity_error(exc):
                raise DuplicateVoteError("You have already upvoted this post.") from exc
            raise

        if t_type == "question":
            cursor.execute(
                "UPDATE placement_qa_questions SET upvote_count = upvote_count + 1, updated_at = ? WHERE id = ?",
                (now, t_id),
            )
            cursor.execute("SELECT upvote_count FROM placement_qa_questions WHERE id = ?", (t_id,))
        else:
            cursor.execute(
                "UPDATE placement_qa_answers SET upvote_count = upvote_count + 1, updated_at = ? WHERE id = ?",
                (now, t_id),
            )
            cursor.execute("SELECT upvote_count FROM placement_qa_answers WHERE id = ?", (t_id,))

        new_count = int(cursor.fetchone()["upvote_count"])
        conn.commit()
        return {
            "success": True,
            "target_type": t_type,
            "target_id": t_id,
            "upvote_count": new_count,
            "user_has_voted": True,
        }


def accept_answer(question_id: str, answer_id: str, acting_user_id: str) -> Dict[str, Any]:
    """Marks `answer_id` as the accepted answer on `question_id` (asker-only)."""
    q_id = (question_id or "").strip()
    a_id = (answer_id or "").strip()
    uid = str(acting_user_id or "").strip()
    if not uid:
        raise ValidationError("Signed-in student account is required.")
    if not q_id or not a_id:
        raise ValidationError("question_id and answer_id are required.")

    now = _utc_now_iso()
    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, author_user_id, moderation_status FROM placement_qa_questions WHERE id = ?",
            (q_id,),
        )
        q_row = cursor.fetchone()
        if not q_row or str(q_row["moderation_status"]).lower() == "rejected":
            raise KeyError(f"Question '{q_id}' not found.")

        if str(q_row["author_user_id"]) != uid:
            raise PermissionError("Only the student who asked this question can mark an accepted answer.")

        cursor.execute(
            """
            SELECT id, question_id, moderation_status FROM placement_qa_answers
            WHERE id = ? AND question_id = ?
            """,
            (a_id, q_id),
        )
        a_row = cursor.fetchone()
        if not a_row or str(a_row["moderation_status"]).lower() == "rejected":
            raise KeyError(f"Answer '{a_id}' not found on question '{q_id}'.")

        cursor.execute(
            "UPDATE placement_qa_answers SET is_accepted = 0, updated_at = ? WHERE question_id = ?",
            (now, q_id),
        )
        cursor.execute(
            "UPDATE placement_qa_answers SET is_accepted = 1, updated_at = ? WHERE id = ?",
            (now, a_id),
        )
        cursor.execute(
            "UPDATE placement_qa_questions SET accepted_answer_id = ?, updated_at = ? WHERE id = ?",
            (a_id, now, q_id),
        )
        conn.commit()
        return {
            "success": True,
            "question_id": q_id,
            "accepted_answer_id": a_id,
        }


def report_post(
    target_type: str,
    target_id: str,
    reporter_user_id: str,
    reason: str = "Inappropriate or misleading placement post.",
) -> Dict[str, Any]:
    """Reports a question or answer for moderator review in the moderation queue."""
    t_type = (target_type or "").strip().lower()
    if t_type not in {"question", "answer"}:
        raise ValidationError("target_type must be 'question' or 'answer'.")

    t_id = (target_id or "").strip()
    uid = str(reporter_user_id or "").strip()
    if not uid:
        raise ValidationError("Signed-in student account is required to report a post.")
    if not t_id:
        raise ValidationError("target_id is required.")

    clean_reason = sanitize_qa_text(
        reason or "Inappropriate or misleading placement post.",
        field_name="reason",
        min_len=MIN_REPORT_REASON_LEN,
        max_len=MAX_REPORT_REASON_LEN,
        preserve_newlines=False,
    )
    report_id = f"qar-{uuid.uuid4().hex[:12]}"
    now = _utc_now_iso()

    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()

        if t_type == "question":
            cursor.execute(
                "SELECT id, moderation_status FROM placement_qa_questions WHERE id = ?",
                (t_id,),
            )
        else:
            cursor.execute(
                "SELECT id, moderation_status FROM placement_qa_answers WHERE id = ?",
                (t_id,),
            )
        target_row = cursor.fetchone()
        if not target_row or str(target_row["moderation_status"]).lower() == "rejected":
            raise KeyError(f"{t_type.title()} '{t_id}' not found.")

        cursor.execute(
            """
            SELECT id FROM placement_qa_reports
            WHERE target_type = ? AND target_id = ? AND reporter_user_id = ?
            """,
            (t_type, t_id, uid),
        )
        if cursor.fetchone():
            raise DuplicateReportError(
                "You have already reported this post for moderation review.",
                {"report": "Already reported."},
            )

        try:
            cursor.execute(
                """
                INSERT INTO placement_qa_reports (
                    id, target_type, target_id, reporter_user_id, reason, status, created_at
                ) VALUES (?, ?, ?, ?, ?, 'open', ?)
                """,
                (report_id, t_type, t_id, uid, clean_reason, now),
            )
        except Exception as exc:
            if is_integrity_error(exc):
                raise DuplicateReportError("You have already reported this post.") from exc
            raise

        if t_type == "question":
            cursor.execute(
                """
                UPDATE placement_qa_questions
                SET is_reported = 1, report_count = report_count + 1,
                    moderation_status = 'flagged', updated_at = ?
                WHERE id = ?
                """,
                (now, t_id),
            )
            cursor.execute("SELECT report_count FROM placement_qa_questions WHERE id = ?", (t_id,))
        else:
            cursor.execute(
                """
                UPDATE placement_qa_answers
                SET is_reported = 1, report_count = report_count + 1,
                    moderation_status = 'flagged', updated_at = ?
                WHERE id = ?
                """,
                (now, t_id),
            )
            cursor.execute("SELECT report_count FROM placement_qa_answers WHERE id = ?", (t_id,))

        report_count = int(cursor.fetchone()["report_count"])
        conn.commit()
        return {
            "success": True,
            "report_id": report_id,
            "target_type": t_type,
            "target_id": t_id,
            "report_count": report_count,
            "moderation_url": "/admin/moderation",
        }


def list_available_tags() -> Dict[str, List[str]]:
    """Returns distinct company, round, and topic tags present along with curated defaults."""
    companies: set[str] = set()
    rounds: set[str] = set(ROUND_TAG_OPTIONS)
    topics: set[str] = set(TOPIC_TAG_OPTIONS)

    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT DISTINCT company_tag, round_tag, topic_tag
            FROM placement_qa_questions
            WHERE moderation_status != 'rejected'
            """
        )
        for r in cursor.fetchall():
            if r["company_tag"]:
                companies.add(r["company_tag"])
            if r["round_tag"]:
                rounds.add(r["round_tag"])
            if r["topic_tag"]:
                topics.add(r["topic_tag"])

    all_tags = sorted({t for t in (companies | rounds | topics) if t})
    return {
        "companies": sorted(companies),
        "rounds": sorted(rounds),
        "topics": sorted(topics),
        "all_tags": all_tags,
    }


def get_qa_moderation_queue(
    status_filter: Optional[str] = None,
    limit: int = 50,
) -> Dict[str, Any]:
    """Fetches reported or flagged Placement Q&A questions and answers for moderator review."""
    safe_limit = max(1, min(100, int(limit or 50)))
    clean_status = (status_filter or "").strip().lower()

    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT moderation_status, COUNT(*) AS cnt FROM placement_qa_questions GROUP BY moderation_status"
        )
        q_counts = {r["moderation_status"]: int(r["cnt"]) for r in cursor.fetchall()}
        cursor.execute(
            "SELECT moderation_status, COUNT(*) AS cnt FROM placement_qa_answers GROUP BY moderation_status"
        )
        a_counts = {r["moderation_status"]: int(r["cnt"]) for r in cursor.fetchall()}

        items: List[Dict[str, Any]] = []

        q_where = "WHERE (is_reported = 1 OR moderation_status IN ('flagged', 'rejected'))"
        q_params: List[Any] = []
        if clean_status and clean_status != "all":
            q_where = "WHERE LOWER(moderation_status) = ?"
            q_params.append(clean_status)

        cursor.execute(
            "SELECT id, author_label, title, body, company_tag, round_tag, topic_tag, "
            "is_reported, report_count, moderation_status, created_at "
            "FROM placement_qa_questions "
            + q_where
            + " ORDER BY is_reported DESC, report_count DESC, created_at DESC LIMIT ?",
            q_params + [safe_limit],
        )
        for row in cursor.fetchall():
            cursor.execute(
                "SELECT reason, status, created_at FROM placement_qa_reports "
                "WHERE target_type = 'question' AND target_id = ? ORDER BY created_at DESC",
                (row["id"],),
            )
            items.append({
                "target_type": "question",
                "target_id": row["id"],
                "author_label": row["author_label"],
                "title": row["title"],
                "excerpt": row["body"][:240],
                "company_tag": row["company_tag"],
                "round_tag": row["round_tag"],
                "topic_tag": row["topic_tag"],
                "is_reported": bool(row["is_reported"]),
                "report_count": int(row["report_count"] or 0),
                "moderation_status": row["moderation_status"],
                "created_at": row["created_at"],
                "reports": [dict(r) for r in cursor.fetchall()],
            })

        cursor.execute(
            "SELECT a.id, a.question_id, a.author_label, a.body, a.is_reported, "
            "a.report_count, a.moderation_status, a.created_at, q.title AS question_title "
            "FROM placement_qa_answers a "
            "LEFT JOIN placement_qa_questions q ON q.id = a.question_id "
            "WHERE (a.is_reported = 1 OR a.moderation_status IN ('flagged', 'rejected')) "
            "ORDER BY a.is_reported DESC, a.report_count DESC, a.created_at DESC LIMIT ?",
            (safe_limit,),
        )
        for row in cursor.fetchall():
            if clean_status and clean_status != "all" and str(row["moderation_status"]).lower() != clean_status:
                continue
            cursor.execute(
                "SELECT reason, status, created_at FROM placement_qa_reports "
                "WHERE target_type = 'answer' AND target_id = ? ORDER BY created_at DESC",
                (row["id"],),
            )
            items.append({
                "target_type": "answer",
                "target_id": row["id"],
                "question_id": row["question_id"],
                "author_label": row["author_label"],
                "title": f"Answer on: {row['question_title'] or row['question_id']}",
                "excerpt": row["body"][:240],
                "company_tag": "",
                "round_tag": "",
                "topic_tag": "",
                "is_reported": bool(row["is_reported"]),
                "report_count": int(row["report_count"] or 0),
                "moderation_status": row["moderation_status"],
                "created_at": row["created_at"],
                "reports": [dict(r) for r in cursor.fetchall()],
            })

        items.sort(key=lambda it: (it["report_count"], str(it.get("created_at") or "")), reverse=True)
        return {
            "summary": {
                "flagged": q_counts.get("flagged", 0) + a_counts.get("flagged", 0),
                "rejected": q_counts.get("rejected", 0) + a_counts.get("rejected", 0),
                "approved": q_counts.get("approved", 0) + a_counts.get("approved", 0),
            },
            "items": items[:safe_limit],
        }


def moderate_qa_post(
    target_type: str,
    target_id: str,
    action: str,
    moderator_id: str = "admin",
    reason: str = "",
) -> Dict[str, Any]:
    """Executes moderator action (`approve`, `dismiss_report`, `reject`) on a Q&A post."""
    t_type = (target_type or "").strip().lower()
    if t_type not in {"question", "answer"}:
        raise ValidationError("target_type must be 'question' or 'answer'.")

    act = (action or "").strip().lower()
    if act not in {"approve", "dismiss_report", "reject"}:
        raise ValueError("Invalid moderation action. Use 'approve', 'dismiss_report', or 'reject'.")

    t_id = (target_id or "").strip()
    now = _utc_now_iso()

    with get_connection() as conn:
        ensure_placement_qa_schema(conn)
        cursor = conn.cursor()

        if t_type == "question":
            cursor.execute("SELECT id FROM placement_qa_questions WHERE id = ?", (t_id,))
        else:
            cursor.execute("SELECT id, question_id, is_accepted FROM placement_qa_answers WHERE id = ?", (t_id,))
        row = cursor.fetchone()
        if not row:
            raise KeyError(f"{t_type.title()} '{t_id}' not found.")

        if act in {"approve", "dismiss_report"}:
            new_status = "approved"
            report_status = "dismissed" if act == "dismiss_report" else "reviewed"
            if t_type == "question":
                cursor.execute(
                    "UPDATE placement_qa_questions SET moderation_status = 'approved', is_reported = 0, updated_at = ? WHERE id = ?",
                    (now, t_id),
                )
            else:
                cursor.execute(
                    "UPDATE placement_qa_answers SET moderation_status = 'approved', is_reported = 0, updated_at = ? WHERE id = ?",
                    (now, t_id),
                )
        else:
            new_status = "rejected"
            report_status = "removed"
            if t_type == "question":
                cursor.execute(
                    "UPDATE placement_qa_questions SET moderation_status = 'rejected', is_reported = 0, updated_at = ? WHERE id = ?",
                    (now, t_id),
                )
            else:
                cursor.execute(
                    "UPDATE placement_qa_answers SET moderation_status = 'rejected', is_reported = 0, is_accepted = 0, updated_at = ? WHERE id = ?",
                    (now, t_id),
                )
                cursor.execute(
                    "UPDATE placement_qa_questions SET answer_count = MAX(0, answer_count - 1), "
                    "accepted_answer_id = CASE WHEN accepted_answer_id = ? THEN NULL ELSE accepted_answer_id END, "
                    "updated_at = ? WHERE id = ?",
                    (t_id, now, row["question_id"]),
                )

        cursor.execute(
            """
            UPDATE placement_qa_reports
            SET status = ?, reviewed_by = ?, reviewed_at = ?
            WHERE target_type = ? AND target_id = ?
            """,
            (report_status, str(moderator_id or "admin"), now, t_type, t_id),
        )
        conn.commit()
        return {
            "success": True,
            "target_type": t_type,
            "target_id": t_id,
            "moderation_status": new_status,
            "report_status": report_status,
        }
