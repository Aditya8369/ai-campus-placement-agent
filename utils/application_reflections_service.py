"""
Application Round Reflections Service (#986).

Manages private post-round interview reflections attached to tracked applications:
- Tracks interview/assessment rounds and completion state per tracked application.
- Stores private per-round reflections (what went well, what was hard, topics to revise,
  and 1-5 confidence rating) editable after creation.
- Aggregates recurring topics to revise case-insensitively for the owner and maps them
  to relevant practice areas across the platform.
- Enforces strict owner-only read/write/delete access on every entry.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import uuid
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

from utils.database import get_db_connection

_MAX_FIELD_LEN = 2000
_MAX_ROUND_NAME_LEN = 120
_MAX_TOPICS = 20

_PRACTICE_AREA_RULES: List[Tuple[Tuple[str, ...], str, str, str]] = [
    (
        (
            "dp", "dynamic programming", "graph", "graphs", "tree", "trees",
            "binary tree", "bst", "array", "arrays", "string", "strings",
            "linked list", "stack", "queue", "recursion", "backtracking",
            "binary search", "heap", "priority queue", "sliding window",
            "two pointer", "trie", "greedy", "sorting", "dsa", "algorithm",
            "algorithms", "data structure", "data structures", "leetcode",
            "hash map", "hashmap", "bit manipulation",
        ),
        "Coding Practice",
        "/coding-practice",
        "fa-code",
    ),
    (
        (
            "sql", "dbms", "database", "databases", "normalization", "indexing",
            "acid", "transaction", "transactions", "os", "operating system",
            "operating systems", "process", "thread", "concurrency", "deadlock",
            "memory", "network", "networking", "http", "rest", "api",
            "system design", "oop", "object oriented", "python", "java",
            "c++", "flask", "django", "react", "javascript", "docker",
        ),
        "Technical Question Bank",
        "/interview/question-bank",
        "fa-layer-group",
    ),
    (
        (
            "star", "behavioral", "behavioural", "leadership", "conflict",
            "teamwork", "tell me about yourself", "self intro", "self-intro",
            "story", "stories", "ownership",
        ),
        "STAR Behavioral Stories",
        "/stories",
        "fa-star",
    ),
    (
        (
            "hr", "strength", "weakness", "salary", "negotiation",
            "why this company", "motivation", "cultural fit", "culture fit",
        ),
        "HR Answer Bank",
        "/interview/hr-answer-bank",
        "fa-clipboard-question",
    ),
    (
        (
            "aptitude", "quant", "quantitative", "probability", "permutation",
            "combination", "puzzle", "puzzles", "logical", "reasoning",
            "verbal", "data interpretation",
        ),
        "Aptitude Practice",
        "/aptitude",
        "fa-stopwatch",
    ),
    (
        ("gd", "group discussion", "current affairs", "debate", "communication"),
        "Group Discussion Practice",
        "/group-discussion",
        "fa-users-rectangle",
    ),
]


def ensure_reflections_tables() -> None:
    """Ensures round & reflection tables and indexes exist in the active DB."""
    conn = get_db_connection()
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS application_rounds (
                    id TEXT PRIMARY KEY,
                    application_id TEXT NOT NULL,
                    student_id TEXT NOT NULL,
                    round_name TEXT NOT NULL,
                    round_number INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'scheduled',
                    completed_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (application_id) REFERENCES job_applications(id) ON DELETE CASCADE
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_app_rounds_app_student "
                "ON application_rounds (application_id, student_id, round_number ASC)"
            )
            conn.execute("""
                CREATE TABLE IF NOT EXISTS application_round_reflections (
                    id TEXT PRIMARY KEY,
                    student_id TEXT NOT NULL,
                    application_id TEXT NOT NULL,
                    round_id TEXT NOT NULL UNIQUE,
                    round_name TEXT NOT NULL DEFAULT '',
                    company_name TEXT NOT NULL DEFAULT '',
                    role_title TEXT NOT NULL DEFAULT '',
                    went_well TEXT NOT NULL DEFAULT '',
                    what_was_hard TEXT NOT NULL DEFAULT '',
                    topics_to_revise_json TEXT NOT NULL DEFAULT '[]',
                    confidence_rating INTEGER NOT NULL DEFAULT 3,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (application_id) REFERENCES job_applications(id) ON DELETE CASCADE,
                    FOREIGN KEY (round_id) REFERENCES application_rounds(id) ON DELETE CASCADE
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_reflections_student_created "
                "ON application_round_reflections (student_id, updated_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_reflections_app_student "
                "ON application_round_reflections (application_id, student_id)"
            )
    finally:
        conn.close()


def normalize_topics(raw_topics: Union[None, str, Iterable[Any]]) -> List[str]:
    """
    Parses a comma/newline-separated string or list of topics into clean strings,
    deduplicating case-insensitively while preserving readable casing.
    """
    if raw_topics is None:
        return []
    if isinstance(raw_topics, str):
        parts = re.split(r"[,;\n]+", raw_topics)
    elif isinstance(raw_topics, Iterable):
        parts = [str(item) for item in raw_topics if item is not None]
    else:
        return []

    seen_lower = set()
    cleaned: List[str] = []
    for part in parts:
        collapsed = " ".join(str(part).strip().split())
        if not collapsed:
            continue
        collapsed = collapsed[:100]
        key = collapsed.lower()
        if key in seen_lower:
            continue
        seen_lower.add(key)
        cleaned.append(collapsed)
        if len(cleaned) >= _MAX_TOPICS:
            break
    return cleaned


def map_topic_to_practice_links(topic: str) -> List[Dict[str, str]]:
    """
    Maps a revision topic string to relevant practice areas across the app.
    Always returns at least one practice area link.
    """
    topic_clean = " ".join((topic or "").strip().split())
    topic_lower = topic_clean.lower()
    encoded = urllib.parse.quote_plus(topic_clean)
    links: List[Dict[str, str]] = []
    seen_labels = set()

    for keywords, label, base_url, icon in _PRACTICE_AREA_RULES:
        if any(
            re.search(r"\b" + re.escape(kw) + r"\b", topic_lower)
            if len(kw) <= 3
            else kw in topic_lower
            for kw in keywords
        ):
            if base_url == "/interview/question-bank":
                url = f"{base_url}?q={encoded}"
            elif base_url == "/coding-practice":
                url = f"{base_url}?topic={encoded}"
            else:
                url = base_url
            if label not in seen_labels:
                links.append({"label": label, "url": url, "icon": icon})
                seen_labels.add(label)

    if not links:
        links.append(
            {
                "label": "Interview Flashcards",
                "url": f"/interview/flashcards?topic={encoded}",
                "icon": "fa-clone",
            }
        )
        links.append(
            {
                "label": "Coding Practice",
                "url": f"/coding-practice?topic={encoded}",
                "icon": "fa-code",
            }
        )
    elif "/coding-practice" in {lnk["url"].split("?")[0] for lnk in links}:
        links.append(
            {
                "label": "Spaced Repetition",
                "url": "/coding-practice/spaced-repetition",
                "icon": "fa-repeat",
            }
        )

    return links


def _validate_rating(raw_rating: Any) -> int:
    try:
        rating = int(raw_rating)
    except (TypeError, ValueError) as exc:
        raise ValueError("Confidence rating must be an integer between 1 and 5.") from exc
    if rating < 1 or rating > 5:
        raise ValueError("Confidence rating must be between 1 and 5.")
    return rating


def _row_to_round_dict(row: Any) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "application_id": row["application_id"],
        "student_id": row["student_id"],
        "round_name": row["round_name"],
        "round_number": int(row["round_number"] or 1),
        "status": row["status"],
        "is_completed": row["status"] == "completed",
        "completed_at": str(row["completed_at"]) if row["completed_at"] else None,
        "created_at": str(row["created_at"]) if row["created_at"] else None,
        "updated_at": str(row["updated_at"]) if row["updated_at"] else None,
    }


def _row_to_reflection_dict(row: Any) -> Dict[str, Any]:
    try:
        topics = json.loads(row["topics_to_revise_json"] or "[]")
        if not isinstance(topics, list):
            topics = []
    except Exception:
        topics = []
    return {
        "id": row["id"],
        "student_id": row["student_id"],
        "application_id": row["application_id"],
        "round_id": row["round_id"],
        "round_name": row["round_name"],
        "company_name": row["company_name"],
        "role_title": row["role_title"],
        "went_well": row["went_well"],
        "what_was_hard": row["what_was_hard"],
        "topics_to_revise": topics,
        "confidence_rating": int(row["confidence_rating"] or 3),
        "created_at": str(row["created_at"]) if row["created_at"] else None,
        "updated_at": str(row["updated_at"]) if row["updated_at"] else None,
    }


class ApplicationReflectionsService:
    """Owner-scoped service for tracked application rounds and post-round reflections."""

    @staticmethod
    def _verify_application_owner(cursor: Any, application_id: str, student_id: str) -> Dict[str, Any]:
        cursor.execute(
            "SELECT id, student_id, company_name, role_title, status FROM job_applications WHERE id = ?",
            (application_id,),
        )
        app_row = cursor.fetchone()
        if not app_row:
            raise LookupError("Application not found.")
        if app_row["student_id"] != student_id:
            raise PermissionError("You do not have permission to access this application.")
        return dict(app_row)

    @classmethod
    def create_round(
        cls,
        student_id: str,
        application_id: str,
        round_name: str,
        completed: bool = False,
    ) -> Dict[str, Any]:
        ensure_reflections_tables()
        clean_name = " ".join((round_name or "").strip().split())[:_MAX_ROUND_NAME_LEN]
        if not clean_name:
            raise ValueError("Round name is required.")

        now_iso = datetime.now(timezone.utc).isoformat()
        status = "completed" if completed else "scheduled"
        completed_at = now_iso if completed else None
        round_id = f"rnd-{uuid.uuid4().hex[:12]}"

        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.cursor()
                cls._verify_application_owner(cursor, application_id, student_id)
                cursor.execute(
                    "SELECT COALESCE(MAX(round_number), 0) AS max_num FROM application_rounds WHERE application_id = ?",
                    (application_id,),
                )
                row = cursor.fetchone()
                next_num = int(row["max_num"] if row else 0) + 1
                cursor.execute(
                    """
                    INSERT INTO application_rounds
                    (id, application_id, student_id, round_name, round_number, status, completed_at, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        round_id,
                        application_id,
                        student_id,
                        clean_name,
                        next_num,
                        status,
                        completed_at,
                        now_iso,
                        now_iso,
                    ),
                )
                cursor.execute("SELECT * FROM application_rounds WHERE id = ?", (round_id,))
                saved = _row_to_round_dict(cursor.fetchone())
                saved["reflection"] = None
                return saved
        finally:
            conn.close()

    @classmethod
    def mark_round_complete(
        cls,
        student_id: str,
        application_id: str,
        round_id: str,
    ) -> Dict[str, Any]:
        ensure_reflections_tables()
        now_iso = datetime.now(timezone.utc).isoformat()

        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.cursor()
                cls._verify_application_owner(cursor, application_id, student_id)
                cursor.execute(
                    "SELECT * FROM application_rounds WHERE id = ? AND application_id = ?",
                    (round_id, application_id),
                )
                round_row = cursor.fetchone()
                if not round_row:
                    raise LookupError("Interview round not found.")
                if round_row["student_id"] != student_id:
                    raise PermissionError("Only the owner can update this round.")

                cursor.execute(
                    """
                    UPDATE application_rounds
                    SET status = 'completed',
                        completed_at = COALESCE(completed_at, ?),
                        updated_at = ?
                    WHERE id = ? AND student_id = ?
                    """,
                    (now_iso, now_iso, round_id, student_id),
                )
                cursor.execute("SELECT * FROM application_rounds WHERE id = ?", (round_id,))
                updated = _row_to_round_dict(cursor.fetchone())
                cursor.execute(
                    "SELECT * FROM application_round_reflections WHERE round_id = ? AND student_id = ?",
                    (round_id, student_id),
                )
                ref_row = cursor.fetchone()
                updated["reflection"] = _row_to_reflection_dict(ref_row) if ref_row else None
                return updated
        finally:
            conn.close()

    @classmethod
    def list_rounds_with_reflections(cls, student_id: str, application_id: str) -> List[Dict[str, Any]]:
        ensure_reflections_tables()
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cls._verify_application_owner(cursor, application_id, student_id)
            cursor.execute(
                """
                SELECT * FROM application_rounds
                WHERE application_id = ? AND student_id = ?
                ORDER BY round_number ASC, created_at ASC
                """,
                (application_id, student_id),
            )
            rounds = [_row_to_round_dict(r) for r in cursor.fetchall()]

            cursor.execute(
                """
                SELECT * FROM application_round_reflections
                WHERE application_id = ? AND student_id = ?
                """,
                (application_id, student_id),
            )
            reflections_by_round = {
                r["round_id"]: _row_to_reflection_dict(r)
                for r in cursor.fetchall()
            }
            for rnd in rounds:
                rnd["reflection"] = reflections_by_round.get(rnd["id"])
            return rounds
        finally:
            conn.close()

    @classmethod
    def save_reflection(
        cls,
        student_id: str,
        application_id: Optional[str] = None,
        round_id: Optional[str] = None,
        round_name: Optional[str] = None,
        went_well: str = "",
        what_was_hard: str = "",
        topics_to_revise: Union[None, str, Iterable[Any]] = None,
        confidence_rating: Any = 3,
        reflection_id: Optional[str] = None,
        mark_complete: bool = False,
    ) -> Dict[str, Any]:
        ensure_reflections_tables()

        clean_well = (went_well or "").strip()[:_MAX_FIELD_LEN]
        clean_hard = (what_was_hard or "").strip()[:_MAX_FIELD_LEN]
        clean_topics = normalize_topics(topics_to_revise)
        rating = _validate_rating(confidence_rating)

        if not (clean_well or clean_hard or clean_topics):
            raise ValueError(
                "Please record at least what went well, what was hard, or topics to revise."
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.cursor()

                if reflection_id:
                    cursor.execute(
                        "SELECT * FROM application_round_reflections WHERE id = ?",
                        (reflection_id,),
                    )
                    existing = cursor.fetchone()
                    if not existing:
                        raise LookupError("Reflection entry not found.")
                    if existing["student_id"] != student_id:
                        raise PermissionError("Only the owner can edit this reflection.")

                    new_round_name = (
                        " ".join((round_name or "").strip().split())[:_MAX_ROUND_NAME_LEN]
                        or existing["round_name"]
                    )
                    cursor.execute(
                        """
                        UPDATE application_round_reflections
                        SET round_name = ?,
                            went_well = ?,
                            what_was_hard = ?,
                            topics_to_revise_json = ?,
                            confidence_rating = ?,
                            updated_at = ?
                        WHERE id = ? AND student_id = ?
                        """,
                        (
                            new_round_name,
                            clean_well,
                            clean_hard,
                            json.dumps(clean_topics),
                            rating,
                            now_iso,
                            reflection_id,
                            student_id,
                        ),
                    )
                    cursor.execute(
                        "SELECT * FROM application_round_reflections WHERE id = ?",
                        (reflection_id,),
                    )
                    return _row_to_reflection_dict(cursor.fetchone())

                if not application_id:
                    raise ValueError("application_id is required to create a reflection.")

                app_info = cls._verify_application_owner(cursor, application_id, student_id)

                if round_id:
                    cursor.execute(
                        "SELECT * FROM application_rounds WHERE id = ?",
                        (round_id,),
                    )
                    rnd = cursor.fetchone()
                    if not rnd:
                        raise LookupError("Interview round not found.")
                    if rnd["student_id"] != student_id or rnd["application_id"] != application_id:
                        raise PermissionError("Only the owner can access this round.")

                    if rnd["status"] != "completed":
                        if mark_complete:
                            cursor.execute(
                                """
                                UPDATE application_rounds
                                SET status = 'completed',
                                    completed_at = COALESCE(completed_at, ?),
                                    updated_at = ?
                                WHERE id = ? AND student_id = ?
                                """,
                                (now_iso, now_iso, round_id, student_id),
                            )
                        else:
                            raise ValueError(
                                "Mark this round complete before adding a reflection."
                            )
                    resolved_round_id = rnd["id"]
                    resolved_round_name = (
                        " ".join((round_name or "").strip().split())[:_MAX_ROUND_NAME_LEN]
                        or rnd["round_name"]
                    )
                else:
                    if not mark_complete:
                        raise ValueError(
                            "A completed round is required before adding a reflection."
                        )
                    clean_round_name = (
                        " ".join((round_name or "").strip().split())[:_MAX_ROUND_NAME_LEN]
                        or f"{app_info.get('status') or 'Interview'} Round"
                    )
                    cursor.execute(
                        "SELECT COALESCE(MAX(round_number), 0) AS max_num FROM application_rounds WHERE application_id = ?",
                        (application_id,),
                    )
                    max_row = cursor.fetchone()
                    next_num = int(max_row["max_num"] if max_row else 0) + 1
                    resolved_round_id = f"rnd-{uuid.uuid4().hex[:12]}"
                    cursor.execute(
                        """
                        INSERT INTO application_rounds
                        (id, application_id, student_id, round_name, round_number, status, completed_at, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, 'completed', ?, ?, ?)
                        """,
                        (
                            resolved_round_id,
                            application_id,
                            student_id,
                            clean_round_name,
                            next_num,
                            now_iso,
                            now_iso,
                            now_iso,
                        ),
                    )
                    resolved_round_name = clean_round_name

                # Upsert reflection per round_id
                cursor.execute(
                    "SELECT * FROM application_round_reflections WHERE round_id = ?",
                    (resolved_round_id,),
                )
                existing_for_round = cursor.fetchone()
                if existing_for_round:
                    if existing_for_round["student_id"] != student_id:
                        raise PermissionError("Only the owner can edit this reflection.")
                    ref_id = existing_for_round["id"]
                    cursor.execute(
                        """
                        UPDATE application_round_reflections
                        SET round_name = ?,
                            went_well = ?,
                            what_was_hard = ?,
                            topics_to_revise_json = ?,
                            confidence_rating = ?,
                            updated_at = ?
                        WHERE id = ? AND student_id = ?
                        """,
                        (
                            resolved_round_name,
                            clean_well,
                            clean_hard,
                            json.dumps(clean_topics),
                            rating,
                            now_iso,
                            ref_id,
                            student_id,
                        ),
                    )
                else:
                    ref_id = f"ref-{uuid.uuid4().hex[:12]}"
                    cursor.execute(
                        """
                        INSERT INTO application_round_reflections
                        (id, student_id, application_id, round_id, round_name, company_name, role_title,
                         went_well, what_was_hard, topics_to_revise_json, confidence_rating, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            ref_id,
                            student_id,
                            application_id,
                            resolved_round_id,
                            resolved_round_name,
                            app_info.get("company_name") or "",
                            app_info.get("role_title") or "",
                            clean_well,
                            clean_hard,
                            json.dumps(clean_topics),
                            rating,
                            now_iso,
                            now_iso,
                        ),
                    )

                cursor.execute(
                    "SELECT * FROM application_round_reflections WHERE id = ?",
                    (ref_id,),
                )
                return _row_to_reflection_dict(cursor.fetchone())
        finally:
            conn.close()

    @classmethod
    def get_reflection(cls, student_id: str, reflection_id: str) -> Dict[str, Any]:
        ensure_reflections_tables()
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM application_round_reflections WHERE id = ?",
                (reflection_id,),
            )
            row = cursor.fetchone()
            if not row:
                raise LookupError("Reflection entry not found.")
            if row["student_id"] != student_id:
                raise PermissionError("Only the owner can read this reflection.")
            return _row_to_reflection_dict(row)
        finally:
            conn.close()

    @classmethod
    def delete_reflection(cls, student_id: str, reflection_id: str) -> bool:
        ensure_reflections_tables()
        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT id, student_id FROM application_round_reflections WHERE id = ?",
                    (reflection_id,),
                )
                row = cursor.fetchone()
                if not row:
                    raise LookupError("Reflection entry not found.")
                if row["student_id"] != student_id:
                    raise PermissionError("Only the owner can delete this reflection.")
                cursor.execute(
                    "DELETE FROM application_round_reflections WHERE id = ? AND student_id = ?",
                    (reflection_id, student_id),
                )
                return cursor.rowcount > 0
        finally:
            conn.close()

    @classmethod
    def list_user_reflections(cls, student_id: str) -> List[Dict[str, Any]]:
        ensure_reflections_tables()
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT * FROM application_round_reflections
                WHERE student_id = ?
                ORDER BY updated_at DESC, created_at DESC
                """,
                (student_id,),
            )
            return [_row_to_reflection_dict(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    @classmethod
    def aggregate_recurring_topics(cls, reflections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Aggregates topics to revise case-insensitively across a user's reflections,
        sorted by highest frequency first, and attaches matching practice area links.
        """
        buckets: Dict[str, Dict[str, Any]] = {}
        for ref in reflections:
            seen_in_ref = set()
            rating = int(ref.get("confidence_rating") or 3)
            company = (ref.get("company_name") or "").strip()
            for raw_topic in ref.get("topics_to_revise") or []:
                cleaned = " ".join(str(raw_topic or "").strip().split())
                if not cleaned:
                    continue
                norm = cleaned.lower()
                if norm in seen_in_ref:
                    continue
                seen_in_ref.add(norm)

                bucket = buckets.setdefault(
                    norm,
                    {
                        "normalized_topic": norm,
                        "display_variants": Counter(),
                        "count": 0,
                        "confidence_sum": 0,
                        "companies": set(),
                        "reflection_ids": [],
                    },
                )
                bucket["display_variants"][cleaned] += 1
                bucket["count"] += 1
                bucket["confidence_sum"] += rating
                if company:
                    bucket["companies"].add(company)
                bucket["reflection_ids"].append(ref.get("id"))

        aggregated: List[Dict[str, Any]] = []
        for norm, info in buckets.items():
            # Prefer a capitalized/mixed-case variant when counts tie
            display_label = max(
                info["display_variants"].items(),
                key=lambda kv: (kv[1], kv[0] != kv[0].lower(), kv[0]),
            )[0]
            count = info["count"]
            avg_conf = round(info["confidence_sum"] / count, 1) if count else 0.0
            aggregated.append(
                {
                    "topic": display_label,
                    "normalized_topic": norm,
                    "count": count,
                    "is_recurring": count >= 2,
                    "average_confidence": avg_conf,
                    "companies": sorted(info["companies"]),
                    "reflection_ids": info["reflection_ids"],
                    "practice_links": map_topic_to_practice_links(display_label),
                }
            )

        aggregated.sort(key=lambda item: (-item["count"], item["normalized_topic"]))
        return aggregated

    @classmethod
    def get_reflections_dashboard_data(cls, student_id: str) -> Dict[str, Any]:
        """Returns complete owner-private reflections list, recurring topics, and summary metrics."""
        reflections = cls.list_user_reflections(student_id)
        topics = cls.aggregate_recurring_topics(reflections)
        total = len(reflections)
        avg_confidence = (
            round(sum(r["confidence_rating"] for r in reflections) / total, 1)
            if total
            else 0.0
        )
        recurring_only = [t for t in topics if t["is_recurring"]]

        return {
            "reflections": reflections,
            "topics": topics,
            "recurring_topics": recurring_only,
            "summary": {
                "total_reflections": total,
                "average_confidence": avg_confidence,
                "distinct_topics_count": len(topics),
                "recurring_topics_count": len(recurring_only),
                "top_topic": topics[0]["topic"] if topics else None,
            },
        }
