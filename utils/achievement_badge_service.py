"""
Milestone Achievement Badges Service (#1222)
============================================
Loads schema-validated badge rules from data/achievement_badges.json,
evaluates deterministic quality-first criteria from student activity,
awards each unlocked badge once per user with an immutable earned_at date,
and manages per-badge public profile visibility.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
DEFAULT_BADGES_PATH = os.path.join(DATA_DIR, "achievement_badges.json")
DEFAULT_BADGES_SCHEMA_PATH = os.path.join(
    DATA_DIR, "schemas", "achievement_badges.schema.json"
)

ALLOWED_CATEGORIES = ("milestone", "quality", "growth", "consistency", "practice", "outcome")
ALLOWED_COLORS = ("primary", "success", "info", "warning", "danger", "secondary", "dark")
ALLOWED_METRICS = (
    "completed_analyses_count",
    "best_ats_score",
    "max_ats_improvement",
    "longest_or_current_streak",
    "completed_mock_interviews",
    "offers_logged_count",
)
ALLOWED_OPERATORS = (">=", ">", "==")

OFFER_STATUSES = frozenset({"selected", "offer", "offer accepted"})

_SLUG_RE = re.compile(r"^[a-z0-9_]+$")
_ICON_RE = re.compile(r"^fa-[a-z0-9 -]+$")
_REQUIRED_TOP_KEYS = {"schema_version", "badges"}
_REQUIRED_BADGE_KEYS = {"id", "title", "category", "description", "icon", "color", "rule"}
_REQUIRED_RULE_KEYS = {"metric", "operator", "threshold", "quality_guard"}

_BADGE_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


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


def ensure_achievement_badges_table(conn: sqlite3.Connection) -> None:
    """Ensure `student_achievement_badges` table and index exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS student_achievement_badges (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            badge_id TEXT NOT NULL,
            earned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            is_public INTEGER NOT NULL DEFAULT 0,
            evidence_summary TEXT NOT NULL DEFAULT '',
            UNIQUE(student_id, badge_id)
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_student_badges_sid "
        "ON student_achievement_badges(student_id)"
    )
    conn.commit()


def validate_badge_definitions_data(
    data: Any,
    schema: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Validate achievement badge definitions JSON against schema rules without
    requiring third-party validation dependencies in CI or local tests.
    """
    errors: List[str] = []
    warnings: List[str] = []

    if schema is not None:
        if not isinstance(schema, dict) or "properties" not in schema:
            errors.append("Badge schema file must be a JSON object with 'properties'.")

    if not isinstance(data, dict):
        return {
            "valid": False,
            "errors": ["Badge definitions root must be a JSON object."],
            "warnings": warnings,
            "badge_count": 0,
        }

    missing_top = _REQUIRED_TOP_KEYS - set(data.keys())
    extra_top = set(data.keys()) - _REQUIRED_TOP_KEYS
    if missing_top:
        errors.append(f"Missing required top-level keys: {sorted(missing_top)}")
    if extra_top:
        errors.append(f"Unexpected top-level keys: {sorted(extra_top)}")

    schema_ver = data.get("schema_version")
    if not isinstance(schema_ver, str) or not schema_ver.strip():
        errors.append("schema_version must be a non-empty string.")

    badges = data.get("badges")
    seen_ids = set()
    if not isinstance(badges, list) or len(badges) < 4:
        errors.append("badges must be a list with at least 4 milestone badge definitions.")
        badges = []
    else:
        for idx, badge in enumerate(badges):
            prefix = f"badges[{idx}]"
            if not isinstance(badge, dict):
                errors.append(f"{prefix} must be an object.")
                continue

            missing_b = _REQUIRED_BADGE_KEYS - set(badge.keys())
            extra_b = set(badge.keys()) - _REQUIRED_BADGE_KEYS
            if missing_b:
                errors.append(f"{prefix} missing required fields: {sorted(missing_b)}")
            if extra_b:
                errors.append(f"{prefix} has unexpected fields: {sorted(extra_b)}")

            bid = badge.get("id")
            if not isinstance(bid, str) or not _SLUG_RE.match(bid):
                errors.append(f"{prefix}.id must match ^[a-z0-9_]+$.")
            elif bid in seen_ids:
                errors.append(f"Duplicate badge id '{bid}' in {prefix}.")
            else:
                seen_ids.add(bid)

            if not isinstance(badge.get("title"), str) or len(badge["title"].strip()) < 4:
                errors.append(f"{prefix}.title must be at least 4 characters.")
            if badge.get("category") not in ALLOWED_CATEGORIES:
                errors.append(f"{prefix}.category must be one of {ALLOWED_CATEGORIES}.")
            if not isinstance(badge.get("description"), str) or len(badge["description"].strip()) < 10:
                errors.append(f"{prefix}.description must be at least 10 characters.")

            icon = badge.get("icon")
            if not isinstance(icon, str) or not _ICON_RE.match(icon):
                errors.append(f"{prefix}.icon must be a valid FontAwesome class starting with 'fa-'.")

            if badge.get("color") not in ALLOWED_COLORS:
                errors.append(f"{prefix}.color must be one of {ALLOWED_COLORS}.")

            rule = badge.get("rule")
            if not isinstance(rule, dict):
                errors.append(f"{prefix}.rule must be an object.")
            else:
                missing_r = _REQUIRED_RULE_KEYS - set(rule.keys())
                extra_r = set(rule.keys()) - _REQUIRED_RULE_KEYS
                if missing_r:
                    errors.append(f"{prefix}.rule missing required fields: {sorted(missing_r)}")
                if extra_r:
                    errors.append(f"{prefix}.rule has unexpected fields: {sorted(extra_r)}")
                if rule.get("metric") not in ALLOWED_METRICS:
                    errors.append(f"{prefix}.rule.metric must be one of {ALLOWED_METRICS}.")
                if rule.get("operator") not in ALLOWED_OPERATORS:
                    errors.append(f"{prefix}.rule.operator must be one of {ALLOWED_OPERATORS}.")
                threshold = rule.get("threshold")
                if not _is_strict_int(threshold) or threshold < 1:
                    errors.append(f"{prefix}.rule.threshold must be an integer >= 1.")
                guard = rule.get("quality_guard")
                if not isinstance(guard, str) or len(guard.strip()) < 10:
                    errors.append(f"{prefix}.rule.quality_guard must be at least 10 characters.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "badge_count": len(badges),
    }


def validate_badge_definitions_file(
    data_path: str = DEFAULT_BADGES_PATH,
    schema_path: str = DEFAULT_BADGES_SCHEMA_PATH,
) -> Dict[str, Any]:
    """Read badge definitions JSON and schema JSON from disk and validate them."""
    if not os.path.exists(data_path):
        return {
            "valid": False,
            "errors": [f"Badge definitions file not found: {data_path}"],
            "warnings": [],
            "badge_count": 0,
        }

    try:
        with open(data_path, "r", encoding="utf-8") as df:
            data = json.load(df)
    except Exception as exc:
        return {
            "valid": False,
            "errors": [f"Failed to parse badge definitions JSON: {exc}"],
            "warnings": [],
            "badge_count": 0,
        }

    schema = None
    if schema_path:
        if not os.path.exists(schema_path):
            return {
                "valid": False,
                "errors": [f"Badge schema file not found: {schema_path}"],
                "warnings": [],
                "badge_count": 0,
            }
        try:
            with open(schema_path, "r", encoding="utf-8") as sf:
                schema = json.load(sf)
        except Exception as exc:
            return {
                "valid": False,
                "errors": [f"Failed to parse badge schema JSON: {exc}"],
                "warnings": [],
                "badge_count": 0,
            }

    return validate_badge_definitions_data(data, schema=schema)


def load_badge_definitions(data_path: str = DEFAULT_BADGES_PATH) -> List[Dict[str, Any]]:
    """Load and mtime-cache milestone badge definitions."""
    mtime = os.path.getmtime(data_path)
    cached = _BADGE_CACHE.get(data_path)
    if cached and cached[0] == mtime:
        return list(cached[1].get("badges", []))

    with open(data_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    _BADGE_CACHE[data_path] = (mtime, payload)
    return list(payload.get("badges", []))


def evaluate_badge_rule(rule: Dict[str, Any], metrics: Dict[str, Any]) -> bool:
    """Deterministically evaluate one badge rule against collected metrics."""
    metric_name = str(rule.get("metric") or "")
    operator = str(rule.get("operator") or ">=")
    threshold = int(rule.get("threshold") or 0)
    raw_value = metrics.get(metric_name, 0)
    try:
        value = float(raw_value or 0)
    except (TypeError, ValueError):
        value = 0.0

    if operator == ">=":
        return value >= threshold
    if operator == ">":
        return value > threshold
    if operator == "==":
        return int(value) == threshold
    return False


def collect_student_badge_metrics(
    student_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, int]:
    """
    Collect deterministic preparation milestone metrics from existing tables for `student_id`.
    Gracefully handles partial schemas when run in isolated tests.
    """
    sid = str(student_id or "").strip()
    metrics: Dict[str, int] = {
        "completed_analyses_count": 0,
        "best_ats_score": 0,
        "max_ats_improvement": 0,
        "longest_or_current_streak": 0,
        "completed_mock_interviews": 0,
        "offers_logged_count": 0,
    }
    if not sid:
        return metrics

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        cursor = conn.cursor()

        # 1. Analyses count, peak ATS score, and genuine chronological ATS improvement
        if _table_exists(conn, "analyses"):
            cursor.execute(
                """
                SELECT results_json FROM analyses
                WHERE student_id = ?
                ORDER BY created_at ASC, rowid ASC
                """,
                (sid,),
            )
            ats_history: List[int] = []
            rows = cursor.fetchall()
            metrics["completed_analyses_count"] = len(rows)
            for row in rows:
                try:
                    parsed = json.loads(row[0] or "{}")
                    ats = int((parsed.get("resume_analysis") or {}).get("ats_score") or 0)
                except Exception:
                    ats = 0
                if ats > 0:
                    ats_history.append(ats)

            if ats_history:
                metrics["best_ats_score"] = max(ats_history)
            if len(ats_history) >= 2:
                running_min = ats_history[0]
                best_gain = 0
                for score in ats_history[1:]:
                    best_gain = max(best_gain, score - running_min)
                    running_min = min(running_min, score)
                metrics["max_ats_improvement"] = best_gain

        # 2. Streak days
        if _table_exists(conn, "student_streaks"):
            cursor.execute(
                "SELECT current_streak, longest_streak FROM student_streaks WHERE student_id = ?",
                (sid,),
            )
            streak_row = cursor.fetchone()
            if streak_row:
                metrics["longest_or_current_streak"] = max(
                    int(streak_row[0] or 0),
                    int(streak_row[1] or 0),
                )

        # 3. Completed mock interviews only (completed = 1 prevents quantity-without-completion gaming)
        if _table_exists(conn, "interviews") and _table_exists(conn, "analyses"):
            cursor.execute(
                """
                SELECT COUNT(*) FROM interviews i
                JOIN analyses a ON i.analysis_id = a.id
                WHERE a.student_id = ? AND i.completed = 1
                """,
                (sid,),
            )
            row = cursor.fetchone()
            metrics["completed_mock_interviews"] = int(row[0] or 0) if row else 0

        # 4. Logged placement selection / offers
        if _table_exists(conn, "job_applications"):
            cursor.execute(
                "SELECT status FROM job_applications WHERE student_id = ?",
                (sid,),
            )
            offers = sum(
                1
                for r in cursor.fetchall()
                if str(r[0] or "").strip().lower() in OFFER_STATUSES
            )
            metrics["offers_logged_count"] = offers

        return metrics
    finally:
        if close_after:
            conn.close()


def _format_earned_date(raw_ts: Any) -> str:
    txt = str(raw_ts or "").strip()
    if not txt:
        return ""
    try:
        dt = datetime.fromisoformat(txt.replace("Z", "+00:00"))
        return dt.strftime("%b %d, %Y")
    except Exception:
        return txt[:10]


def evaluate_and_award_badges(
    student_id: str,
    *,
    metrics_override: Optional[Dict[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
    data_path: str = DEFAULT_BADGES_PATH,
) -> Dict[str, Any]:
    """
    Evaluate all badge rules for `student_id`, awarding any newly qualified badge ONCE
    via UNIQUE(student_id, badge_id) without overwriting existing `earned_at` timestamps.
    """
    sid = str(student_id or "").strip()
    definitions = load_badge_definitions(data_path)
    if not sid or sid == "demo_visitor":
        return {"student_id": sid, "metrics": {}, "newly_awarded": [], "awarded_count": 0}

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_achievement_badges_table(conn)
        metrics = dict(metrics_override) if metrics_override is not None else collect_student_badge_metrics(sid, conn=conn)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT badge_id FROM student_achievement_badges WHERE student_id = ?",
            (sid,),
        )
        already_earned = {str(r[0]) for r in cursor.fetchall()}

        newly_awarded: List[Dict[str, Any]] = []
        now_iso = datetime.now(timezone.utc).isoformat()

        for badge in definitions:
            bid = badge["id"]
            if bid in already_earned:
                continue
            rule = badge["rule"]
            if evaluate_badge_rule(rule, metrics):
                metric_val = metrics.get(rule["metric"], 0)
                evidence = f"{rule['metric']} = {metric_val} (threshold {rule['operator']} {rule['threshold']})"
                cursor.execute(
                    """
                    INSERT OR IGNORE INTO student_achievement_badges (
                        id, student_id, badge_id, earned_at, is_public, evidence_summary
                    ) VALUES (?, ?, ?, ?, 0, ?)
                    """,
                    (f"bdg_{uuid.uuid4().hex[:12]}", sid, bid, now_iso, evidence),
                )
                if cursor.rowcount > 0:
                    newly_awarded.append(
                        {
                            "badge_id": bid,
                            "title": badge["title"],
                            "earned_at": now_iso,
                            "evidence_summary": evidence,
                        }
                    )

        if newly_awarded:
            conn.commit()

        return {
            "student_id": sid,
            "metrics": metrics,
            "newly_awarded": newly_awarded,
            "awarded_count": len(already_earned) + len(newly_awarded),
        }
    finally:
        if close_after:
            conn.close()


def set_badge_public_visibility(
    student_id: str,
    badge_id: str,
    is_public: bool,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Update public showcase visibility for an earned badge owned by `student_id`."""
    sid = str(student_id or "").strip()
    bid = str(badge_id or "").strip()
    if not sid or not bid:
        raise ValueError("student_id and badge_id are required.")

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_achievement_badges_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE student_achievement_badges
            SET is_public = ?
            WHERE student_id = ? AND badge_id = ?
            """,
            (1 if is_public else 0, sid, bid),
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise LookupError("Badge has not been earned yet by this student.")
        return {
            "success": True,
            "student_id": sid,
            "badge_id": bid,
            "is_public": bool(is_public),
        }
    finally:
        if close_after:
            conn.close()


def get_student_badges_summary(
    student_id: str,
    *,
    evaluate: bool = True,
    conn: Optional[sqlite3.Connection] = None,
    data_path: str = DEFAULT_BADGES_PATH,
) -> Dict[str, Any]:
    """Return all badge definitions annotated with earned state, date earned, and public toggle."""
    sid = str(student_id or "default_student").strip() or "default_student"
    definitions = load_badge_definitions(data_path)

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_achievement_badges_table(conn)
        if evaluate:
            eval_res = evaluate_and_award_badges(sid, conn=conn, data_path=data_path)
            metrics = eval_res["metrics"]
        else:
            metrics = collect_student_badge_metrics(sid, conn=conn)

        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT badge_id, earned_at, is_public, evidence_summary
            FROM student_achievement_badges
            WHERE student_id = ?
            """,
            (sid,),
        )
        earned_map = {
            str(r[0]): {
                "earned_at": str(r[1]),
                "earned_date_display": _format_earned_date(r[1]),
                "is_public": bool(r[2]),
                "evidence_summary": str(r[3] or ""),
            }
            for r in cursor.fetchall()
        }

        badges_list: List[Dict[str, Any]] = []
        earned_count = 0
        public_count = 0
        for badge in definitions:
            bid = badge["id"]
            earned_row = earned_map.get(bid)
            is_earned = earned_row is not None
            is_public = bool(earned_row["is_public"]) if earned_row else False
            if is_earned:
                earned_count += 1
            if is_public:
                public_count += 1

            rule = badge["rule"]
            metric_val = metrics.get(rule["metric"], 0)
            badges_list.append(
                {
                    **badge,
                    "earned": is_earned,
                    "earned_at": earned_row["earned_at"] if earned_row else None,
                    "earned_date_display": earned_row["earned_date_display"] if earned_row else None,
                    "is_public": is_public,
                    "evidence_summary": earned_row["evidence_summary"] if earned_row else "",
                    "current_metric_value": metric_val,
                }
            )

        return {
            "student_id": sid,
            "total_badges": len(definitions),
            "earned_count": earned_count,
            "public_count": public_count,
            "badges": badges_list,
        }
    finally:
        if close_after:
            conn.close()


def get_public_student_badges(
    student_id: str,
    conn: Optional[sqlite3.Connection] = None,
    data_path: str = DEFAULT_BADGES_PATH,
) -> List[Dict[str, Any]]:
    """Return only earned badges explicitly marked publicly visible by `student_id`."""
    sid = str(student_id or "").strip()
    if not sid:
        return []

    definitions = {b["id"]: b for b in load_badge_definitions(data_path)}
    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_achievement_badges_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT badge_id, earned_at
            FROM student_achievement_badges
            WHERE student_id = ? AND is_public = 1
            ORDER BY earned_at ASC
            """,
            (sid,),
        )
        visible: List[Dict[str, Any]] = []
        for row in cursor.fetchall():
            bid = str(row[0])
            defn = definitions.get(bid)
            if not defn:
                continue
            visible.append(
                {
                    "id": bid,
                    "title": defn["title"],
                    "category": defn["category"],
                    "description": defn["description"],
                    "icon": defn["icon"],
                    "color": defn["color"],
                    "earned_at": str(row[1]),
                    "earned_date_display": _format_earned_date(row[1]),
                }
            )
        return visible
    finally:
        if close_after:
            conn.close()
