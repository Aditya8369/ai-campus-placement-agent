"""
Skill Verification Quiz Service (#989)
======================================
Loads schema-validated 10-question MCQs from data/skill_verification_quizzes.json,
randomizes question order on quiz start, enforces a 7-day retake cooldown,
awards a verified skill marker upon passing, and expires markers after 12 months.
"""

from __future__ import annotations

import json
import os
import random
import re
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from utils.skill_alias_service import get_canonical_skill, normalize_skill_token

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
DEFAULT_QUIZ_BANK_PATH = os.path.join(DATA_DIR, "skill_verification_quizzes.json")
DEFAULT_QUIZ_SCHEMA_PATH = os.path.join(
    DATA_DIR, "schemas", "skill_verification_quizzes.schema.json"
)


def _get_connection() -> sqlite3.Connection:
    """Resolve the active SQLite connection via utils.database."""
    from utils.database import get_db_connection

    return get_db_connection()

QUESTIONS_PER_QUIZ = 10
DEFAULT_PASS_MARK = 7
DEFAULT_RETAKE_COOLDOWN_DAYS = 7
DEFAULT_VALIDITY_DAYS = 365

_SLUG_RE = re.compile(r"^[a-z0-9_-]+$")
_VALID_DIFFICULTIES = {"easy", "medium", "hard"}
_REQUIRED_TOP_KEYS = {
    "schema_version",
    "default_pass_mark",
    "retake_cooldown_days",
    "validity_days",
    "skills",
}
_REQUIRED_SKILL_KEYS = {
    "skill_key",
    "skill_name",
    "category",
    "pass_mark",
    "description",
    "questions",
}
_REQUIRED_QUESTION_KEYS = {
    "id",
    "question",
    "options",
    "correct_index",
    "difficulty",
    "explanation",
}

_BANK_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}

# Map normalized variants or common placement synonyms to quiz keys
_QUIZ_KEY_SYNONYMS = {
    "dsa": "dsa",
    "data structures": "dsa",
    "data structures & algorithms": "dsa",
    "data structures and algorithms": "dsa",
    "algorithms": "dsa",
    "python": "python",
    "sql": "sql",
    "javascript": "javascript",
    "docker": "docker",
    "git": "git",
}


class RetakeLimitError(ValueError):
    """Raised when a student attempts to retake a skill quiz within cooldown."""

    def __init__(
        self,
        message: str,
        next_attempt_at: str,
        remaining_seconds: int,
    ) -> None:
        super().__init__(message)
        self.next_attempt_at = next_attempt_at
        self.remaining_seconds = remaining_seconds


def _is_strict_int(value: Any) -> bool:
    """Return True for integers excluding bool."""
    return type(value) is int


def _utc_now(now: Optional[datetime] = None) -> datetime:
    """Return a timezone-aware UTC datetime."""
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc)


def _to_iso(dt: datetime) -> str:
    """Serialize a UTC datetime cleanly to ISO-8601 string."""
    return _utc_now(dt).isoformat()


def _parse_iso(value: str) -> datetime:
    """Parse stored ISO-8601 timestamp into UTC datetime."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _ensure_tables(conn: sqlite3.Connection) -> None:
    """Defensively ensure skill verification tables exist on active DB connections."""
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS skill_verifications (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            skill_key TEXT NOT NULL,
            skill_name TEXT NOT NULL,
            quiz_id TEXT NOT NULL,
            score INTEGER NOT NULL,
            total_questions INTEGER NOT NULL DEFAULT 10,
            pass_mark INTEGER NOT NULL DEFAULT 7,
            verified_at TIMESTAMP NOT NULL,
            expires_at TIMESTAMP NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, skill_key)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS skill_quiz_attempts (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            skill_key TEXT NOT NULL,
            skill_name TEXT NOT NULL,
            question_ids_json TEXT NOT NULL DEFAULT '[]',
            score INTEGER,
            total_questions INTEGER NOT NULL DEFAULT 10,
            pass_mark INTEGER NOT NULL DEFAULT 7,
            passed INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'started',
            started_at TIMESTAMP NOT NULL,
            completed_at TIMESTAMP
        )
    """)
    conn.commit()


def _validate_question(
    question: Any,
    skill_key: str,
    q_idx: int,
    seen_question_ids: set,
    errors: List[str],
    warnings: List[str],
) -> None:
    """Validate a single multiple-choice question object."""
    prefix = f"skills[{skill_key}].questions[{q_idx}]"
    if not isinstance(question, dict):
        errors.append(f"{prefix} must be an object.")
        return

    extra_q = set(question.keys()) - _REQUIRED_QUESTION_KEYS
    missing_q = _REQUIRED_QUESTION_KEYS - set(question.keys())
    if missing_q:
        errors.append(f"{prefix} missing required fields: {sorted(missing_q)}")
    if extra_q:
        errors.append(f"{prefix} has unexpected fields: {sorted(extra_q)}")

    q_id = question.get("id")
    if not isinstance(q_id, str) or not _SLUG_RE.match(q_id):
        errors.append(f"{prefix}.id must match ^[a-z0-9_-]+$.")
    elif q_id in seen_question_ids:
        errors.append(f"Duplicate question id '{q_id}' in {prefix}.")
    else:
        seen_question_ids.add(q_id)

    prompt = question.get("question")
    if not isinstance(prompt, str) or len(prompt.strip()) < 10:
        errors.append(f"{prefix}.question must be a string with at least 10 characters.")

    options = question.get("options")
    if not isinstance(options, list) or len(options) != 4:
        errors.append(f"{prefix}.options must contain exactly 4 choices.")
    else:
        cleaned_opts = []
        for opt_idx, opt in enumerate(options):
            if not isinstance(opt, str) or not opt.strip():
                errors.append(f"{prefix}.options[{opt_idx}] must be a non-empty string.")
            else:
                cleaned_opts.append(opt.strip())
        if len(cleaned_opts) == 4 and len(set(cleaned_opts)) != 4:
            errors.append(f"{prefix}.options must contain 4 distinct choices.")

    correct_idx = question.get("correct_index")
    if not _is_strict_int(correct_idx) or not (0 <= correct_idx <= 3):
        errors.append(f"{prefix}.correct_index must be an integer between 0 and 3.")

    diff = question.get("difficulty")
    if diff not in _VALID_DIFFICULTIES:
        errors.append(f"{prefix}.difficulty must be one of {sorted(_VALID_DIFFICULTIES)}.")

    explanation = question.get("explanation")
    if not isinstance(explanation, str) or len(explanation.strip()) < 10:
        errors.append(
            f"{prefix}.explanation must be a string with at least 10 characters."
        )


def validate_quiz_bank_data(
    data: Any,
    schema: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Validate a skill verification quiz bank payload against schema constraints.
    Does not require third-party dependencies so CI and local tests run identically.
    """
    errors: List[str] = []
    warnings: List[str] = []

    if schema is not None:
        if not isinstance(schema, dict) or "properties" not in schema:
            errors.append("Quiz schema file must be a JSON object with 'properties'.")

    if not isinstance(data, dict):
        return {
            "valid": False,
            "errors": ["Quiz bank root must be a JSON object."],
            "warnings": warnings,
            "skill_count": 0,
            "question_count": 0,
        }

    missing_top = _REQUIRED_TOP_KEYS - set(data.keys())
    extra_top = set(data.keys()) - _REQUIRED_TOP_KEYS
    if missing_top:
        errors.append(f"Missing top-level fields: {sorted(missing_top)}")
    if extra_top:
        errors.append(f"Unexpected top-level fields: {sorted(extra_top)}")

    if not isinstance(data.get("schema_version"), str) or not data.get("schema_version", "").strip():
        errors.append("schema_version must be a non-empty string.")

    for field, low, high in (
        ("default_pass_mark", 1, QUESTIONS_PER_QUIZ),
        ("retake_cooldown_days", 1, 90),
        ("validity_days", 30, 730),
    ):
        val = data.get(field)
        if not _is_strict_int(val) or not (low <= val <= high):
            errors.append(f"{field} must be an integer between {low} and {high}.")

    skills = data.get("skills")
    if not isinstance(skills, list) or not skills:
        errors.append("skills must be a non-empty array.")
        skills_list: List[Any] = []
    else:
        skills_list = skills

    seen_skill_keys = set()
    seen_skill_names = set()
    seen_question_ids = set()
    total_questions = 0

    for idx, skill in enumerate(skills_list):
        if not isinstance(skill, dict):
            errors.append(f"skills[{idx}] must be an object.")
            continue

        missing_sk = _REQUIRED_SKILL_KEYS - set(skill.keys())
        extra_sk = set(skill.keys()) - _REQUIRED_SKILL_KEYS
        if missing_sk:
            errors.append(f"skills[{idx}] missing required fields: {sorted(missing_sk)}")
        if extra_sk:
            errors.append(f"skills[{idx}] has unexpected fields: {sorted(extra_sk)}")

        skill_key = skill.get("skill_key")
        if not isinstance(skill_key, str) or not _SLUG_RE.match(skill_key):
            errors.append(f"skills[{idx}].skill_key must match ^[a-z0-9_-]+$.")
            key_label = f"idx_{idx}"
        else:
            key_label = skill_key
            if skill_key in seen_skill_keys:
                errors.append(f"Duplicate skill_key '{skill_key}'.")
            seen_skill_keys.add(skill_key)

        skill_name = skill.get("skill_name")
        if not isinstance(skill_name, str) or not skill_name.strip():
            errors.append(f"skills[{key_label}].skill_name must be a non-empty string.")
        else:
            lowered = skill_name.strip().lower()
            if lowered in seen_skill_names:
                errors.append(f"Duplicate skill_name '{skill_name}'.")
            seen_skill_names.add(lowered)

        category = skill.get("category")
        if not isinstance(category, str) or not category.strip():
            errors.append(f"skills[{key_label}].category must be a non-empty string.")

        pass_mark = skill.get("pass_mark")
        if not _is_strict_int(pass_mark) or not (1 <= pass_mark <= QUESTIONS_PER_QUIZ):
            errors.append(
                f"skills[{key_label}].pass_mark must be an integer between 1 and {QUESTIONS_PER_QUIZ}."
            )

        desc = skill.get("description")
        if not isinstance(desc, str) or len(desc.strip()) < 10:
            errors.append(
                f"skills[{key_label}].description must be at least 10 characters."
            )

        questions = skill.get("questions")
        if not isinstance(questions, list) or len(questions) != QUESTIONS_PER_QUIZ:
            count = len(questions) if isinstance(questions, list) else 0
            errors.append(
                f"skills[{key_label}].questions must contain exactly {QUESTIONS_PER_QUIZ} items (found {count})."
            )
            continue

        total_questions += len(questions)
        for q_idx, question in enumerate(questions):
            _validate_question(
                question, key_label, q_idx, seen_question_ids, errors, warnings
            )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "skill_count": len(skills_list),
        "question_count": total_questions,
    }


def validate_quiz_bank_file(
    data_path: str = DEFAULT_QUIZ_BANK_PATH,
    schema_path: str = DEFAULT_QUIZ_SCHEMA_PATH,
) -> Dict[str, Any]:
    """Load and validate a quiz bank JSON file and its accompanying schema file."""
    errors: List[str] = []
    schema_obj: Optional[Dict[str, Any]] = None

    if not os.path.exists(schema_path):
        errors.append(f"Schema file not found: {schema_path}")
    else:
        try:
            with open(schema_path, "r", encoding="utf-8") as sf:
                schema_obj = json.load(sf)
        except Exception as exc:
            errors.append(f"Invalid JSON in schema file {schema_path}: {exc}")

    if not os.path.exists(data_path):
        errors.append(f"Quiz bank file not found: {data_path}")
        return {
            "valid": False,
            "errors": errors,
            "warnings": [],
            "skill_count": 0,
            "question_count": 0,
        }

    try:
        with open(data_path, "r", encoding="utf-8") as df:
            data_obj = json.load(df)
    except Exception as exc:
        errors.append(f"Invalid JSON in quiz bank {data_path}: {exc}")
        return {
            "valid": False,
            "errors": errors,
            "warnings": [],
            "skill_count": 0,
            "question_count": 0,
        }

    result = validate_quiz_bank_data(data_obj, schema=schema_obj)
    if errors:
        result["errors"] = errors + result["errors"]
        result["valid"] = False
    return result


def load_quiz_bank(
    data_path: str = DEFAULT_QUIZ_BANK_PATH,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """Load and cache the validated quiz bank dictionary."""
    mtime = os.path.getmtime(data_path)
    cached = _BANK_CACHE.get(data_path)
    if not force_reload and cached and cached[0] == mtime:
        return cached[1]

    with open(data_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    validation = validate_quiz_bank_data(payload)
    if not validation["valid"]:
        raise ValueError(
            "Invalid skill verification quiz bank: " + "; ".join(validation["errors"])
        )

    _BANK_CACHE[data_path] = (mtime, payload)
    return payload


def _resolve_skill_entry(
    skill_identifier: str,
    bank: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Resolve a skill key, display name, or known alias to its quiz entry."""
    if not skill_identifier or not isinstance(skill_identifier, str):
        return None

    raw = skill_identifier.strip()
    if not raw:
        return None

    lowered = raw.lower()
    canonical = get_canonical_skill(raw)
    norm_raw = normalize_skill_token(raw)
    norm_canonical = normalize_skill_token(canonical)

    mapped_synonym = _QUIZ_KEY_SYNONYMS.get(lowered) or _QUIZ_KEY_SYNONYMS.get(norm_canonical)

    for entry in bank.get("skills", []):
        if entry["skill_key"].lower() == lowered:
            return entry
        if entry["skill_name"].strip().lower() == lowered:
            return entry
        entry_norm = normalize_skill_token(entry["skill_name"])
        if entry_norm and (entry_norm == norm_raw or entry_norm == norm_canonical):
            return entry
        if mapped_synonym and entry["skill_key"].lower() == mapped_synonym:
            return entry
    return None


def _get_latest_completed_attempt(
    cursor: sqlite3.Cursor,
    student_id: str,
    skill_key: str,
) -> Optional[sqlite3.Row]:
    """Return the most recent completed quiz attempt for a student and skill."""
    cursor.execute(
        """
        SELECT id, score, total_questions, pass_mark, passed, completed_at
        FROM skill_quiz_attempts
        WHERE student_id = ? AND skill_key = ? AND status = 'completed' AND completed_at IS NOT NULL
        ORDER BY completed_at DESC
        LIMIT 1
        """,
        (student_id, skill_key),
    )
    return cursor.fetchone()


def _cooldown_state(
    latest_attempt: Optional[sqlite3.Row],
    cooldown_days: int,
    now_dt: datetime,
) -> Tuple[bool, Optional[str], int]:
    """Compute whether the student can attempt now, next allowed timestamp, and seconds left."""
    if not latest_attempt or not latest_attempt["completed_at"]:
        return True, None, 0

    completed_dt = _parse_iso(str(latest_attempt["completed_at"]))
    next_allowed_dt = completed_dt + timedelta(days=cooldown_days)
    if now_dt < next_allowed_dt:
        remaining = max(1, int((next_allowed_dt - now_dt).total_seconds()))
        return False, _to_iso(next_allowed_dt), remaining
    return True, _to_iso(next_allowed_dt), 0


def get_verified_skills_for_student(
    student_id: str,
    now: Optional[datetime] = None,
    include_expired: bool = False,
) -> List[Dict[str, Any]]:
    """Return verified skill records for a student, filtering out expired markers by default."""
    if not student_id:
        return []

    now_dt = _utc_now(now)
    conn = _get_connection()
    try:
        _ensure_tables(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, student_id, skill_key, skill_name, quiz_id,
                   score, total_questions, pass_mark, verified_at, expires_at
            FROM skill_verifications
            WHERE student_id = ?
            ORDER BY verified_at DESC
            """,
            (student_id,),
        )
        rows = cursor.fetchall()
    finally:
        conn.close()

    results: List[Dict[str, Any]] = []
    for row in rows:
        expires_dt = _parse_iso(str(row["expires_at"]))
        is_active = expires_dt > now_dt
        if not include_expired and not is_active:
            continue
        results.append(
            {
                "id": row["id"],
                "student_id": row["student_id"],
                "skill_key": row["skill_key"],
                "skill_name": row["skill_name"],
                "quiz_id": row["quiz_id"],
                "score": int(row["score"]),
                "total_questions": int(row["total_questions"]),
                "pass_mark": int(row["pass_mark"]),
                "verified_at": str(row["verified_at"]),
                "expires_at": str(row["expires_at"]),
                "is_active": is_active,
            }
        )
    return results


def build_verified_skill_lookup(
    student_id: str,
    now: Optional[datetime] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Build a case/alias-normalized lookup mapping normalized skill keys/names
    to active verified skill metadata for fast template badge checks.
    """
    lookup: Dict[str, Dict[str, Any]] = {}
    for record in get_verified_skills_for_student(student_id, now=now, include_expired=False):
        keys = {
            record["skill_key"].strip().lower(),
            record["skill_name"].strip().lower(),
            normalize_skill_token(record["skill_key"]),
            normalize_skill_token(record["skill_name"]),
            normalize_skill_token(get_canonical_skill(record["skill_name"])),
        }
        for k in keys:
            if k:
                lookup[k] = record
    return lookup


def get_verified_badge_for_skill(
    skill_name: str,
    verified_lookup: Optional[Dict[str, Dict[str, Any]]],
) -> Optional[Dict[str, Any]]:
    """Return active verification record if a claimed or gap skill matches a verified skill."""
    if not skill_name or not verified_lookup:
        return None

    raw = str(skill_name).strip()
    if not raw:
        return None

    lowered = raw.lower()
    canonical = get_canonical_skill(raw)
    candidates = [
        lowered,
        normalize_skill_token(raw),
        normalize_skill_token(canonical),
        _QUIZ_KEY_SYNONYMS.get(lowered, ""),
        _QUIZ_KEY_SYNONYMS.get(normalize_skill_token(canonical), ""),
    ]
    for candidate in candidates:
        if candidate and candidate in verified_lookup:
            return verified_lookup[candidate]
    return None


def get_quiz_catalog(
    student_id: Optional[str] = None,
    now: Optional[datetime] = None,
    data_path: str = DEFAULT_QUIZ_BANK_PATH,
) -> List[Dict[str, Any]]:
    """Return available skill verification quizzes annotated with student status."""
    bank = load_quiz_bank(data_path=data_path)
    cooldown_days = int(bank.get("retake_cooldown_days", DEFAULT_RETAKE_COOLDOWN_DAYS))
    validity_days = int(bank.get("validity_days", DEFAULT_VALIDITY_DAYS))
    now_dt = _utc_now(now)

    verifications_by_key: Dict[str, Dict[str, Any]] = {}
    latest_attempts_by_key: Dict[str, sqlite3.Row] = {}

    if student_id:
        for item in get_verified_skills_for_student(
            student_id, now=now_dt, include_expired=True
        ):
            verifications_by_key[item["skill_key"]] = item

        conn = _get_connection()
        try:
            _ensure_tables(conn)
            cursor = conn.cursor()
            for entry in bank["skills"]:
                latest = _get_latest_completed_attempt(
                    cursor, student_id, entry["skill_key"]
                )
                if latest is not None:
                    latest_attempts_by_key[entry["skill_key"]] = latest
        finally:
            conn.close()

    catalog: List[Dict[str, Any]] = []
    for entry in bank["skills"]:
        sk = entry["skill_key"]
        ver = verifications_by_key.get(sk)
        latest = latest_attempts_by_key.get(sk)
        can_attempt, next_attempt_at, remaining_seconds = _cooldown_state(
            latest, cooldown_days, now_dt
        )
        catalog.append(
            {
                "skill_key": sk,
                "skill_name": entry["skill_name"],
                "category": entry["category"],
                "description": entry["description"],
                "question_count": len(entry["questions"]),
                "pass_mark": int(entry.get("pass_mark", bank["default_pass_mark"])),
                "retake_cooldown_days": cooldown_days,
                "validity_days": validity_days,
                "is_verified": bool(ver and ver["is_active"]),
                "expired": bool(ver and not ver["is_active"]),
                "verified_at": ver["verified_at"] if ver else None,
                "expires_at": ver["expires_at"] if ver else None,
                "can_attempt": can_attempt if student_id else True,
                "next_attempt_at": next_attempt_at,
                "cooldown_remaining_seconds": remaining_seconds,
                "last_attempt_score": int(latest["score"]) if latest and latest["score"] is not None else None,
                "last_attempt_passed": bool(latest["passed"]) if latest else False,
                "last_attempt_at": str(latest["completed_at"]) if latest else None,
            }
        )
    return catalog


def start_quiz(
    student_id: str,
    skill_identifier: str,
    seed: Optional[int] = None,
    now: Optional[datetime] = None,
    data_path: str = DEFAULT_QUIZ_BANK_PATH,
) -> Dict[str, Any]:
    """
    Start a randomized 10-question verification quiz for a student and skill.
    Enforces the configured 7-day retake cooldown and omits answer keys from output.
    """
    if not student_id:
        raise ValueError("student_id is required to start a quiz.")

    bank = load_quiz_bank(data_path=data_path)
    entry = _resolve_skill_entry(skill_identifier, bank)
    if entry is None:
        raise ValueError(f"No verification quiz found for skill '{skill_identifier}'.")

    skill_key = entry["skill_key"]
    skill_name = entry["skill_name"]
    pass_mark = int(entry.get("pass_mark", bank.get("default_pass_mark", DEFAULT_PASS_MARK)))
    cooldown_days = int(bank.get("retake_cooldown_days", DEFAULT_RETAKE_COOLDOWN_DAYS))
    now_dt = _utc_now(now)

    conn = _get_connection()
    try:
        _ensure_tables(conn)
        cursor = conn.cursor()
        latest = _get_latest_completed_attempt(cursor, student_id, skill_key)
        can_attempt, next_attempt_at, remaining_seconds = _cooldown_state(
            latest, cooldown_days, now_dt
        )
        if not can_attempt and next_attempt_at is not None:
            raise RetakeLimitError(
                f"Retake cooldown active for {skill_name}. Next attempt allowed at {next_attempt_at}.",
                next_attempt_at=next_attempt_at,
                remaining_seconds=remaining_seconds,
            )

        # Abandon stale unsubmitted attempts so refreshing never locks out the student
        cursor.execute(
            """
            UPDATE skill_quiz_attempts
            SET status = 'abandoned'
            WHERE student_id = ? AND skill_key = ? AND status = 'started'
            """,
            (student_id, skill_key),
        )

        questions = list(entry["questions"])
        rng = random.Random(seed) if seed is not None else random.SystemRandom()
        rng.shuffle(questions)

        attempt_id = str(uuid.uuid4())
        ordered_ids = [q["id"] for q in questions]
        started_iso = _to_iso(now_dt)

        cursor.execute(
            """
            INSERT INTO skill_quiz_attempts (
                id, student_id, skill_key, skill_name, question_ids_json,
                total_questions, pass_mark, passed, status, started_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'started', ?)
            """,
            (
                attempt_id,
                student_id,
                skill_key,
                skill_name,
                json.dumps(ordered_ids),
                len(questions),
                pass_mark,
                started_iso,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    sanitized_questions = [
        {
            "index": idx + 1,
            "id": q["id"],
            "question": q["question"],
            "options": list(q["options"]),
            "difficulty": q["difficulty"],
        }
        for idx, q in enumerate(questions)
    ]

    return {
        "attempt_id": attempt_id,
        "skill_key": skill_key,
        "skill_name": skill_name,
        "category": entry["category"],
        "pass_mark": pass_mark,
        "total_questions": len(sanitized_questions),
        "started_at": started_iso,
        "questions": sanitized_questions,
    }


def _normalize_submitted_answers(
    answers: Any,
    ordered_question_ids: List[str],
) -> Dict[str, Optional[int]]:
    """Normalize dict or index-list answer payloads into {question_id: Optional[int]}."""
    normalized: Dict[str, Optional[int]] = {qid: None for qid in ordered_question_ids}
    if answers is None:
        return normalized

    if isinstance(answers, dict):
        for qid, raw_val in answers.items():
            if qid not in normalized or raw_val is None or raw_val == "":
                continue
            if _is_strict_int(raw_val) and 0 <= raw_val <= 3:
                normalized[qid] = raw_val
            elif isinstance(raw_val, str) and raw_val.strip().isdigit():
                parsed = int(raw_val.strip())
                if 0 <= parsed <= 3:
                    normalized[qid] = parsed
                else:
                    raise ValueError(f"Answer index out of range for question '{qid}'.")
            else:
                raise ValueError(f"Invalid answer selection for question '{qid}'.")
        return normalized

    if isinstance(answers, list):
        for idx, item in enumerate(answers):
            if isinstance(item, dict):
                qid = item.get("question_id") or item.get("id")
                sel = item.get("selected_index")
                if qid in normalized and sel is not None:
                    if not _is_strict_int(sel) or not (0 <= sel <= 3):
                        raise ValueError(f"Invalid answer selection for question '{qid}'.")
                    normalized[qid] = sel
            elif idx < len(ordered_question_ids) and item is not None:
                if not _is_strict_int(item) or not (0 <= item <= 3):
                    raise ValueError(f"Invalid answer index at position {idx}.")
                normalized[ordered_question_ids[idx]] = item
        return normalized

    raise ValueError("Answers must be an object mapping question IDs or an array.")


def submit_quiz(
    student_id: str,
    attempt_id: str,
    answers: Any,
    now: Optional[datetime] = None,
    data_path: str = DEFAULT_QUIZ_BANK_PATH,
) -> Dict[str, Any]:
    """
    Grade a started skill verification quiz attempt, enforce pass threshold,
    record cooldown completion timestamp, and grant/refresh verified status on pass.
    """
    if not student_id or not attempt_id:
        raise ValueError("student_id and attempt_id are required.")

    bank = load_quiz_bank(data_path=data_path)
    cooldown_days = int(bank.get("retake_cooldown_days", DEFAULT_RETAKE_COOLDOWN_DAYS))
    validity_days = int(bank.get("validity_days", DEFAULT_VALIDITY_DAYS))
    now_dt = _utc_now(now)

    conn = _get_connection()
    try:
        _ensure_tables(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, student_id, skill_key, skill_name, question_ids_json,
                   total_questions, pass_mark, status
            FROM skill_quiz_attempts
            WHERE id = ?
            """,
            (attempt_id,),
        )
        attempt_row = cursor.fetchone()
        if attempt_row is None:
            raise ValueError(f"Quiz attempt '{attempt_id}' not found.")
        if str(attempt_row["student_id"]) != str(student_id):
            raise PermissionError("You do not have permission to submit this quiz attempt.")
        if attempt_row["status"] != "started":
            raise ValueError("This quiz attempt has already been submitted or closed.")

        skill_key = str(attempt_row["skill_key"])
        entry = _resolve_skill_entry(skill_key, bank)
        if entry is None:
            raise ValueError(f"Quiz configuration for skill '{skill_key}' is unavailable.")

        latest = _get_latest_completed_attempt(cursor, student_id, skill_key)
        can_attempt, next_attempt_at_cd, remaining_seconds = _cooldown_state(
            latest, cooldown_days, now_dt
        )
        if not can_attempt and next_attempt_at_cd is not None:
            raise RetakeLimitError(
                f"Retake cooldown active for {entry['skill_name']}.",
                next_attempt_at=next_attempt_at_cd,
                remaining_seconds=remaining_seconds,
            )

        ordered_ids = json.loads(attempt_row["question_ids_json"] or "[]")
        selected_map = _normalize_submitted_answers(answers, ordered_ids)
        questions_by_id = {q["id"]: q for q in entry["questions"]}

        score = 0
        review: List[Dict[str, Any]] = []
        for qid in ordered_ids:
            q_obj = questions_by_id[qid]
            selected_idx = selected_map.get(qid)
            correct_idx = int(q_obj["correct_index"])
            is_correct = selected_idx is not None and selected_idx == correct_idx
            if is_correct:
                score += 1
            review.append(
                {
                    "question_id": qid,
                    "question": q_obj["question"],
                    "options": list(q_obj["options"]),
                    "selected_index": selected_idx,
                    "correct_index": correct_idx,
                    "is_correct": is_correct,
                    "explanation": q_obj["explanation"],
                }
            )

        pass_mark = int(attempt_row["pass_mark"])
        total_questions = len(ordered_ids)
        passed = score >= pass_mark
        completed_iso = _to_iso(now_dt)
        next_attempt_iso = _to_iso(now_dt + timedelta(days=cooldown_days))

        cursor.execute(
            """
            UPDATE skill_quiz_attempts
            SET score = ?, passed = ?, status = 'completed', completed_at = ?
            WHERE id = ?
            """,
            (score, 1 if passed else 0, completed_iso, attempt_id),
        )

        verified_iso: Optional[str] = None
        expires_iso: Optional[str] = None
        if passed:
            verified_iso = completed_iso
            expires_iso = _to_iso(now_dt + timedelta(days=validity_days))
            verification_id = str(uuid.uuid4())
            cursor.execute(
                """
                INSERT INTO skill_verifications (
                    id, student_id, skill_key, skill_name, quiz_id,
                    score, total_questions, pass_mark, verified_at, expires_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id, skill_key) DO UPDATE SET
                    skill_name = excluded.skill_name,
                    quiz_id = excluded.quiz_id,
                    score = excluded.score,
                    total_questions = excluded.total_questions,
                    pass_mark = excluded.pass_mark,
                    verified_at = excluded.verified_at,
                    expires_at = excluded.expires_at,
                    updated_at = excluded.updated_at
                """,
                (
                    verification_id,
                    student_id,
                    skill_key,
                    entry["skill_name"],
                    attempt_id,
                    score,
                    total_questions,
                    pass_mark,
                    verified_iso,
                    expires_iso,
                    completed_iso,
                ),
            )

        conn.commit()
    finally:
        conn.close()

    return {
        "attempt_id": attempt_id,
        "skill_key": skill_key,
        "skill_name": entry["skill_name"],
        "score": score,
        "total_questions": total_questions,
        "pass_mark": pass_mark,
        "passed": passed,
        "verified": passed,
        "verified_at": verified_iso,
        "expires_at": expires_iso,
        "completed_at": completed_iso,
        "next_attempt_at": next_attempt_iso,
        "review": review,
    }
