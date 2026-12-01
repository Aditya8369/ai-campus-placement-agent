import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from config import Config

COMPETENCY_TAGS: Dict[str, str] = {
    "ownership": "Ownership & Initiative",
    "conflict_resolution": "Conflict Resolution & Teamwork",
    "failure_recovery": "Failure Recovery & Resilience",
    "ambiguity": "Navigating Ambiguity",
    "technical_depth": "Technical Deep-Dive & Architecture",
    "deadline_pressure": "Delivering Under Tight Deadlines",
    "leadership": "Mentorship & Peer Leadership",
}

QUANTIFIED_METRIC_RE = re.compile(
    r"(\b\d+(?:\.\d+)?\s*%|\b\d+(?:,\d{3})*(?:\.\d+)?\s*(?:x|ms|s|sec|seconds|mins|minutes|hours|hrs|days|users|requests|req/s|qps|rps|records|rows|mb|gb|tb|kb|lakh|lakhs|crore|crores|k|m)\b|\$\s*\d+|\₹\s*\d+|\b(?:reduced|improved|increased|cut|boosted|saved|scaled|handled|processed)\b[^.!?\n]{0,35}\b\d+)",
    re.IGNORECASE,
)

PASSIVE_PHRASING_RE = re.compile(
    r"\b(we\s+did|was\s+responsible\s+for|helped\s+with|worked\s+on|assisted\s+in|participated\s+in)\b",
    re.IGNORECASE,
)


class StarStoryStoreError(Exception):
    """Raised when STAR story validation or JSON backup/restore fails."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def get_star_db_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    target_db = db_path or Config.DATABASE_PATH
    os.makedirs(os.path.dirname(target_db) or ".", exist_ok=True)
    conn = sqlite3.connect(target_db)
    conn.row_factory = sqlite3.Row

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS star_stories (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            title TEXT NOT NULL,
            competencies_json TEXT NOT NULL,
            situation TEXT NOT NULL,
            task TEXT NOT NULL,
            action TEXT NOT NULL,
            result TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_star_stories_user ON star_stories(user_id)"
    )
    return conn


def _normalize_competencies(raw_tags: Any) -> List[str]:
    if isinstance(raw_tags, str):
        candidates = [t.strip().lower().replace(" ", "_") for t in raw_tags.split(",") if t.strip()]
    elif isinstance(raw_tags, list):
        candidates = [str(t).strip().lower().replace(" ", "_") for t in raw_tags if str(t).strip()]
    else:
        candidates = []

    valid = list(dict.fromkeys([tag for tag in candidates if tag in COMPETENCY_TAGS]))
    if not valid:
        raise StarStoryStoreError(
            f"Select at least one valid competency tag: {', '.join(COMPETENCY_TAGS.keys())}."
        )
    return valid


def analyze_star_weaknesses_and_metrics(
    situation: str,
    task: str,
    action: str,
    result: str,
) -> Dict[str, Any]:
    """
    Deterministic Weakness & Metric Detector for STAR interview stories:
      1. Checks whether `result` includes at least one quantified outcome (%, latency, scale, time saved).
      2. Checks whether `action` uses individual ownership ('I') rather than vague passive/team-only phrasing.
      3. Verifies adequate detail balance across Action and Result sections.
    """
    warnings: List[str] = []
    strengths: List[str] = []

    clean_s = (situation or "").strip()
    clean_t = (task or "").strip()
    clean_a = (action or "").strip()
    clean_r = (result or "").strip()

    has_quantified_result = bool(QUANTIFIED_METRIC_RE.search(clean_r))
    detected_metrics = [m.group(0).strip() for m in QUANTIFIED_METRIC_RE.finditer(clean_r)]

    if has_quantified_result:
        strengths.append(f"Quantified outcome detected ({', '.join(detected_metrics[:3])}).")
    else:
        warnings.append(
            "Missing quantified outcome in Result: add a concrete number, percentage, latency gain, or user/data scale (e.g., 'reduced API latency by 35%')."
        )

    if len(clean_r.split()) < 10:
        warnings.append(
            "Result section is very brief (< 10 words): explain both the measurable impact and what you learned."
        )

    if len(clean_a.split()) < 15:
        warnings.append(
            "Action section is thin (< 15 words): detail the specific technical steps and trade-offs you personally executed."
        )

    if PASSIVE_PHRASING_RE.search(clean_a) and not re.search(r"\bI\b", clean_a):
        warnings.append(
            "Passive or 'we-only' phrasing detected in Action: clarify your individual contribution using active 'I' statements."
        )
    elif re.search(r"\bI\b", clean_a):
        strengths.append("Clear personal ownership ('I' action statements) in Action.")

    if len(clean_s.split()) < 6 or len(clean_t.split()) < 5:
        warnings.append(
            "Situation or Task lacks context: briefly state the project/team baseline and your specific goal."
        )

    readiness_score = 100
    if not has_quantified_result:
        readiness_score -= 35
    readiness_score -= max(0, (len(warnings) - (0 if has_quantified_result else 1))) * 15
    readiness_score = max(20, min(100, readiness_score))

    return {
        "has_quantified_outcome": has_quantified_result,
        "detected_metrics": detected_metrics,
        "weakness_count": len(warnings),
        "warnings": warnings,
        "strengths": strengths,
        "readiness_score": readiness_score,
    }


def _serialize_story_row(row: sqlite3.Row) -> Dict[str, Any]:
    item = dict(row)
    try:
        tags = json.loads(item.pop("competencies_json", "[]"))
    except json.JSONDecodeError:
        tags = []

    item["competencies"] = tags
    item["competency_labels"] = [COMPETENCY_TAGS.get(t, t.title()) for t in tags]
    item["diagnostics"] = analyze_star_weaknesses_and_metrics(
        situation=item.get("situation", ""),
        task=item.get("task", ""),
        action=item.get("action", ""),
        result=item.get("result", ""),
    )
    return item


def create_star_story(
    user_id: str,
    payload: Dict[str, Any],
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise StarStoryStoreError("Invalid story payload.")

    title = (payload.get("title") or "").strip()
    situation = (payload.get("situation") or "").strip()
    task = (payload.get("task") or "").strip()
    action = (payload.get("action") or "").strip()
    result = (payload.get("result") or "").strip()

    if not title:
        raise StarStoryStoreError("Story title is required.")
    if not (situation and task and action and result):
        raise StarStoryStoreError(
            "All four S-T-A-R fields (Situation, Task, Action, and Result) are required."
        )

    competencies = _normalize_competencies(payload.get("competencies"))
    story_id = f"star-{uuid.uuid4().hex[:12]}"
    now_iso = datetime.now(timezone.utc).isoformat()

    conn = get_star_db_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO star_stories (
                id, user_id, title, competencies_json, situation, task, action, result, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                story_id,
                user_id,
                title[:160],
                json.dumps(competencies),
                situation[:2500],
                task[:2500],
                action[:4000],
                result[:2500],
                now_iso,
                now_iso,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM star_stories WHERE id = ? AND user_id = ?",
            (story_id, user_id),
        ).fetchone()
        return _serialize_story_row(row)
    finally:
        conn.close()


def list_star_stories(
    user_id: str,
    competency_filter: str = "all",
    only_missing_metrics: bool = False,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    clean_comp = (competency_filter or "all").strip().lower()
    if clean_comp != "all" and clean_comp not in COMPETENCY_TAGS:
        raise StarStoryStoreError(f"Unsupported competency filter '{competency_filter}'.")

    conn = get_star_db_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM star_stories WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
        stories = [_serialize_story_row(r) for r in rows]
    finally:
        conn.close()

    if clean_comp != "all":
        stories = [s for s in stories if clean_comp in s["competencies"]]

    if only_missing_metrics:
        stories = [s for s in stories if not s["diagnostics"]["has_quantified_outcome"]]

    return stories


def update_star_story(
    user_id: str,
    story_id: str,
    updates: Dict[str, Any],
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    conn = get_star_db_connection(db_path)
    try:
        existing = conn.execute(
            "SELECT * FROM star_stories WHERE id = ? AND user_id = ?",
            (story_id, user_id),
        ).fetchone()
        if not existing:
            raise StarStoryStoreError("STAR story not found.", status_code=404)

        title = (updates["title"] or "").strip() if "title" in updates else existing["title"]
        situation = (
            (updates["situation"] or "").strip()
            if "situation" in updates
            else existing["situation"]
        )
        task = (updates["task"] or "").strip() if "task" in updates else existing["task"]
        action = (
            (updates["action"] or "").strip() if "action" in updates else existing["action"]
        )
        result = (
            (updates["result"] or "").strip() if "result" in updates else existing["result"]
        )

        if not (title and situation and task and action and result):
            raise StarStoryStoreError("Title and all S-T-A-R fields must remain non-empty.")

        if "competencies" in updates:
            competencies = _normalize_competencies(updates["competencies"])
        else:
            competencies = json.loads(existing["competencies_json"])

        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            UPDATE star_stories
            SET title = ?, competencies_json = ?, situation = ?, task = ?, action = ?, result = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                title[:160],
                json.dumps(competencies),
                situation[:2500],
                task[:2500],
                action[:4000],
                result[:2500],
                now_iso,
                story_id,
                user_id,
            ),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM star_stories WHERE id = ? AND user_id = ?",
            (story_id, user_id),
        ).fetchone()
        return _serialize_story_row(updated)
    finally:
        conn.close()


def delete_star_story(
    user_id: str,
    story_id: str,
    db_path: Optional[str] = None,
) -> bool:
    conn = get_star_db_connection(db_path)
    try:
        cursor = conn.execute(
            "DELETE FROM star_stories WHERE id = ? AND user_id = ?",
            (story_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def export_star_stories_backup(
    user_id: str,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    stories = list_star_stories(user_id=user_id, db_path=db_path)
    portable = [
        {
            "title": s["title"],
            "competencies": s["competencies"],
            "situation": s["situation"],
            "task": s["task"],
            "action": s["action"],
            "result": s["result"],
        }
        for s in stories
    ]
    return {
        "schema": "campus-star-story-bank-v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "count": len(portable),
        "stories": portable,
    }


def import_star_stories_backup(
    user_id: str,
    raw_payload: Any,
    replace_existing: bool = False,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    if isinstance(raw_payload, str):
        try:
            parsed = json.loads(raw_payload)
        except json.JSONDecodeError as exc:
            raise StarStoryStoreError("Invalid JSON backup file.") from exc
    else:
        parsed = raw_payload

    if isinstance(parsed, dict) and isinstance(parsed.get("stories"), list):
        records = parsed["stories"]
    elif isinstance(parsed, list):
        records = parsed
    else:
        raise StarStoryStoreError(
            "JSON backup must be a list of stories or an object containing a 'stories' array."
        )

    validated_entries: List[Dict[str, Any]] = []
    for idx, entry in enumerate(records, start=1):
        if not isinstance(entry, dict):
            raise StarStoryStoreError(f"Story #{idx} in backup must be a JSON object.")
        title = (entry.get("title") or "").strip()
        situation = (entry.get("situation") or "").strip()
        task = (entry.get("task") or "").strip()
        action = (entry.get("action") or "").strip()
        result = (entry.get("result") or "").strip()
        if not (title and situation and task and action and result):
            raise StarStoryStoreError(
                f"Story #{idx} is missing required title or S-T-A-R fields."
            )
        competencies = _normalize_competencies(entry.get("competencies"))
        validated_entries.append(
            {
                "title": title[:160],
                "competencies": competencies,
                "situation": situation[:2500],
                "task": task[:2500],
                "action": action[:4000],
                "result": result[:2500],
            }
        )

    now_iso = datetime.now(timezone.utc).isoformat()
    conn = get_star_db_connection(db_path)
    try:
        if replace_existing:
            conn.execute("DELETE FROM star_stories WHERE user_id = ?", (user_id,))

        for item in validated_entries:
            conn.execute(
                """
                INSERT INTO star_stories (
                    id, user_id, title, competencies_json, situation, task, action, result, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"star-{uuid.uuid4().hex[:12]}",
                    user_id,
                    item["title"],
                    json.dumps(item["competencies"]),
                    item["situation"],
                    item["task"],
                    item["action"],
                    item["result"],
                    now_iso,
                    now_iso,
                ),
            )
        conn.commit()
    finally:
        conn.close()

    return {
        "imported_count": len(validated_entries),
        "replaced_existing": replace_existing,
    }