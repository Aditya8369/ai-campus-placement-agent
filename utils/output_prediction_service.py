"""
Code Reading & Output Prediction Practice Service (#1224)
========================================================
Loads schema-validated C, Java, and Python output-prediction, bug-spotting,
and pseudo-code completion questions from data/output_prediction_questions.json.

Evaluates answers strictly against stored expected outputs (zero code execution)
and persists per-user accuracy aggregated by topic.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
DEFAULT_BANK_PATH = os.path.join(DATA_DIR, "output_prediction_questions.json")
DEFAULT_SCHEMA_PATH = os.path.join(
    DATA_DIR, "schemas", "output_prediction_questions.schema.json"
)

ALLOWED_LANGUAGES = ("c", "java", "python")
ALLOWED_TOPICS = ("loops", "pointers", "recursion", "operators")
ALLOWED_DIFFICULTIES = ("easy", "medium", "hard")
ALLOWED_QUESTION_TYPES = ("output_prediction", "find_bug", "complete_pseudocode")

TOPIC_LABELS: Dict[str, str] = {
    "loops": "Loops & Control Flow",
    "pointers": "Pointers & References",
    "recursion": "Recursion & Divide-and-Conquer",
    "operators": "Operators & Expressions",
}

LANGUAGE_LABELS: Dict[str, str] = {
    "c": "C",
    "java": "Java",
    "python": "Python",
}

_SLUG_RE = re.compile(r"^[a-z0-9_-]+$")
_REQUIRED_TOP_KEYS = {"schema_version", "topics", "questions"}
_REQUIRED_TOPIC_KEYS = {"id", "name", "description"}
_REQUIRED_QUESTION_KEYS = {
    "id",
    "language",
    "topic",
    "difficulty",
    "question_type",
    "title",
    "prompt",
    "code_snippet",
    "options",
    "correct_option_index",
    "expected_output",
    "accepted_answers",
    "explanation",
}

_BANK_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _normalize_answer_text(raw: Any) -> str:
    """Normalize whitespace and surrounding punctuation consistently for output comparison."""
    text = str(raw if raw is not None else "").replace("\r\n", "\n").replace("\r", "\n").strip()
    return re.sub(r"[ \t]+", " ", text)


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def ensure_output_prediction_table(conn: sqlite3.Connection) -> None:
    """Ensure `output_prediction_attempts` table and indexes exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS output_prediction_attempts (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            question_id TEXT NOT NULL,
            language TEXT NOT NULL,
            topic TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            submitted_answer TEXT NOT NULL DEFAULT '',
            is_correct INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_output_pred_student_topic "
        "ON output_prediction_attempts(student_id, topic)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_output_pred_student_created "
        "ON output_prediction_attempts(student_id, created_at)"
    )
    conn.commit()


def validate_output_prediction_bank_data(
    data: Any,
    schema: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Validate the output prediction question bank JSON against schema rules without
    requiring third-party schema packages so CI and local tests run deterministically.
    """
    errors: List[str] = []
    warnings: List[str] = []

    if schema is not None:
        if not isinstance(schema, dict) or "properties" not in schema:
            errors.append("Schema file must be a JSON object with 'properties'.")

    if not isinstance(data, dict):
        return {
            "valid": False,
            "errors": ["Question bank root must be a JSON object."],
            "warnings": warnings,
            "topic_count": 0,
            "question_count": 0,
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

    topics = data.get("topics")
    seen_topics = set()
    if not isinstance(topics, list) or len(topics) < 4:
        errors.append("topics must be a list of at least 4 topic definitions.")
        topics = []
    else:
        for idx, t in enumerate(topics):
            prefix = f"topics[{idx}]"
            if not isinstance(t, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            missing_t = _REQUIRED_TOPIC_KEYS - set(t.keys())
            extra_t = set(t.keys()) - _REQUIRED_TOPIC_KEYS
            if missing_t:
                errors.append(f"{prefix} missing required fields: {sorted(missing_t)}")
            if extra_t:
                errors.append(f"{prefix} has unexpected fields: {sorted(extra_t)}")
            tid = t.get("id")
            if tid not in ALLOWED_TOPICS:
                errors.append(f"{prefix}.id '{tid}' must be one of {ALLOWED_TOPICS}.")
            elif tid in seen_topics:
                errors.append(f"Duplicate topic id '{tid}' in {prefix}.")
            else:
                seen_topics.add(tid)
            if not isinstance(t.get("name"), str) or len(t["name"].strip()) < 2:
                errors.append(f"{prefix}.name must be at least 2 characters.")
            if not isinstance(t.get("description"), str) or len(t["description"].strip()) < 10:
                errors.append(f"{prefix}.description must be at least 10 characters.")

    questions = data.get("questions")
    seen_q_ids = set()
    languages_covered = set()
    topics_covered = set()
    difficulties_covered = set()

    if not isinstance(questions, list) or len(questions) < 12:
        errors.append("questions must be an array with at least 12 entries.")
        questions = []
    else:
        for idx, q in enumerate(questions):
            prefix = f"questions[{idx}]"
            if not isinstance(q, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            missing_q = _REQUIRED_QUESTION_KEYS - set(q.keys())
            extra_q = set(q.keys()) - _REQUIRED_QUESTION_KEYS
            if missing_q:
                errors.append(f"{prefix} missing required fields: {sorted(missing_q)}")
            if extra_q:
                errors.append(f"{prefix} has unexpected fields: {sorted(extra_q)}")

            qid = q.get("id")
            if not isinstance(qid, str) or not _SLUG_RE.match(qid):
                errors.append(f"{prefix}.id must match ^[a-z0-9_-]+$.")
            elif qid in seen_q_ids:
                errors.append(f"Duplicate question id '{qid}' in {prefix}.")
            else:
                seen_q_ids.add(qid)

            lang = q.get("language")
            if lang not in ALLOWED_LANGUAGES:
                errors.append(f"{prefix}.language '{lang}' must be one of {ALLOWED_LANGUAGES}.")
            else:
                languages_covered.add(lang)

            topic = q.get("topic")
            if topic not in ALLOWED_TOPICS:
                errors.append(f"{prefix}.topic '{topic}' must be one of {ALLOWED_TOPICS}.")
            else:
                topics_covered.add(topic)

            diff = q.get("difficulty")
            if diff not in ALLOWED_DIFFICULTIES:
                errors.append(f"{prefix}.difficulty '{diff}' must be one of {ALLOWED_DIFFICULTIES}.")
            else:
                difficulties_covered.add(diff)

            qtype = q.get("question_type")
            if qtype not in ALLOWED_QUESTION_TYPES:
                errors.append(
                    f"{prefix}.question_type '{qtype}' must be one of {ALLOWED_QUESTION_TYPES}."
                )

            if not isinstance(q.get("title"), str) or len(q["title"].strip()) < 5:
                errors.append(f"{prefix}.title must be at least 5 characters.")
            if not isinstance(q.get("prompt"), str) or len(q["prompt"].strip()) < 10:
                errors.append(f"{prefix}.prompt must be at least 10 characters.")
            if not isinstance(q.get("code_snippet"), str) or len(q["code_snippet"].strip()) < 5:
                errors.append(f"{prefix}.code_snippet must be at least 5 characters.")
            if not isinstance(q.get("explanation"), str) or len(q["explanation"].strip()) < 15:
                errors.append(f"{prefix}.explanation must be at least 15 characters.")

            options = q.get("options")
            cleaned_opts: List[str] = []
            if not isinstance(options, list) or len(options) != 4:
                errors.append(f"{prefix}.options must contain exactly 4 options.")
            else:
                for o_idx, opt in enumerate(options):
                    if not isinstance(opt, str) or not opt.strip():
                        errors.append(f"{prefix}.options[{o_idx}] must be a non-empty string.")
                    else:
                        cleaned_opts.append(opt.strip())
                if len(cleaned_opts) == 4 and len(set(cleaned_opts)) != 4:
                    errors.append(f"{prefix}.options must contain 4 distinct entries.")

            correct_idx = q.get("correct_option_index")
            if not _is_strict_int(correct_idx) or not (0 <= correct_idx <= 3):
                errors.append(f"{prefix}.correct_option_index must be an integer 0..3.")

            expected_output = q.get("expected_output")
            if not isinstance(expected_output, str) or not expected_output.strip():
                errors.append(f"{prefix}.expected_output must be a non-empty string.")
            elif (
                len(cleaned_opts) == 4
                and _is_strict_int(correct_idx)
                and 0 <= correct_idx <= 3
                and cleaned_opts[correct_idx] != expected_output.strip()
            ):
                errors.append(
                    f"{prefix}.expected_output must match options[correct_option_index] ('{cleaned_opts[correct_idx]}')."
                )

            accepted = q.get("accepted_answers")
            if not isinstance(accepted, list) or not accepted:
                errors.append(f"{prefix}.accepted_answers must be a non-empty array of strings.")
            else:
                norm_accepted = set()
                for a_idx, ans in enumerate(accepted):
                    if not isinstance(ans, str) or not ans.strip():
                        errors.append(f"{prefix}.accepted_answers[{a_idx}] must be a non-empty string.")
                    else:
                        norm_accepted.add(_normalize_answer_text(ans).lower())
                if isinstance(expected_output, str) and expected_output.strip():
                    if _normalize_answer_text(expected_output).lower() not in norm_accepted:
                        errors.append(f"{prefix}.accepted_answers must include expected_output.")

    if questions and set(ALLOWED_LANGUAGES) - languages_covered:
        warnings.append(
            f"Question bank missing language coverage for: {sorted(set(ALLOWED_LANGUAGES) - languages_covered)}"
        )
    if questions and set(ALLOWED_TOPICS) - topics_covered:
        warnings.append(
            f"Question bank missing topic coverage for: {sorted(set(ALLOWED_TOPICS) - topics_covered)}"
        )
    if questions and set(ALLOWED_DIFFICULTIES) - difficulties_covered:
        warnings.append(
            f"Question bank missing difficulty coverage for: {sorted(set(ALLOWED_DIFFICULTIES) - difficulties_covered)}"
        )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "topic_count": len(topics),
        "question_count": len(questions),
    }


def validate_output_prediction_bank_file(
    data_path: str = DEFAULT_BANK_PATH,
    schema_path: str = DEFAULT_SCHEMA_PATH,
) -> Dict[str, Any]:
    """Read JSON question bank and schema files from disk and validate them."""
    if not os.path.exists(data_path):
        return {
            "valid": False,
            "errors": [f"Question bank file not found: {data_path}"],
            "warnings": [],
            "topic_count": 0,
            "question_count": 0,
        }

    try:
        with open(data_path, "r", encoding="utf-8") as df:
            data = json.load(df)
    except Exception as exc:
        return {
            "valid": False,
            "errors": [f"Failed to parse question bank JSON: {exc}"],
            "warnings": [],
            "topic_count": 0,
            "question_count": 0,
        }

    schema = None
    if schema_path:
        if not os.path.exists(schema_path):
            return {
                "valid": False,
                "errors": [f"Schema file not found: {schema_path}"],
                "warnings": [],
                "topic_count": 0,
                "question_count": 0,
            }
        try:
            with open(schema_path, "r", encoding="utf-8") as sf:
                schema = json.load(sf)
        except Exception as exc:
            return {
                "valid": False,
                "errors": [f"Failed to parse schema JSON: {exc}"],
                "warnings": [],
                "topic_count": 0,
                "question_count": 0,
            }

    return validate_output_prediction_bank_data(data, schema=schema)


def load_question_bank(data_path: str = DEFAULT_BANK_PATH) -> Dict[str, Any]:
    """Load and mtime-cache the validated output prediction question bank."""
    mtime = os.path.getmtime(data_path)
    cached = _BANK_CACHE.get(data_path)
    if cached and cached[0] == mtime:
        return cached[1]

    with open(data_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    _BANK_CACHE[data_path] = (mtime, payload)
    return payload


def _public_question_view(question: Dict[str, Any]) -> Dict[str, Any]:
    """Strip expected answers and explanations before serving questions to the client."""
    return {
        "id": question["id"],
        "language": question["language"],
        "language_label": LANGUAGE_LABELS.get(question["language"], question["language"].title()),
        "topic": question["topic"],
        "topic_label": TOPIC_LABELS.get(question["topic"], question["topic"].title()),
        "difficulty": question["difficulty"],
        "question_type": question["question_type"],
        "title": question["title"],
        "prompt": question["prompt"],
        "code_snippet": question["code_snippet"],
        "options": list(question["options"]),
    }


def list_questions(
    *,
    language: Optional[str] = None,
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    include_answers: bool = False,
    data_path: str = DEFAULT_BANK_PATH,
) -> List[Dict[str, Any]]:
    """Return questions filtered cleanly by language, topic, difficulty, and type."""
    bank = load_question_bank(data_path)
    lang_filter = (language or "").strip().lower()
    topic_filter = (topic or "").strip().lower()
    diff_filter = (difficulty or "").strip().lower()
    type_filter = (question_type or "").strip().lower()

    results: List[Dict[str, Any]] = []
    for q in bank.get("questions", []):
        if lang_filter and lang_filter != "all" and q["language"].lower() != lang_filter:
            continue
        if topic_filter and topic_filter != "all" and q["topic"].lower() != topic_filter:
            continue
        if diff_filter and diff_filter != "all" and q["difficulty"].lower() != diff_filter:
            continue
        if type_filter and type_filter != "all" and q["question_type"].lower() != type_filter:
            continue
        results.append(dict(q) if include_answers else _public_question_view(q))
    return results


def evaluate_submission(
    question_id: str,
    *,
    selected_option_index: Optional[int] = None,
    typed_answer: Optional[str] = None,
    data_path: str = DEFAULT_BANK_PATH,
) -> Dict[str, Any]:
    """
    Deterministically evaluate a student's selected option or typed answer against
    the stored expected values without executing any code.
    """
    qid = str(question_id or "").strip()
    if not qid:
        raise ValueError("question_id is required.")

    bank = load_question_bank(data_path)
    target = next((q for q in bank.get("questions", []) if q["id"] == qid), None)
    if not target:
        raise KeyError(f"Unknown question_id: {qid}")

    typed_clean = _normalize_answer_text(typed_answer) if typed_answer is not None else ""
    has_typed = bool(typed_clean)
    has_option = selected_option_index is not None and _is_strict_int(selected_option_index)

    if not has_typed and not has_option:
        raise ValueError("Either selected_option_index or typed_answer is required.")

    submitted_repr = ""
    is_correct = False
    if has_typed:
        submitted_repr = typed_clean
        normalized_accepted = {
            _normalize_answer_text(ans).lower() for ans in target.get("accepted_answers", [])
        }
        is_correct = typed_clean.lower() in normalized_accepted
    else:
        opt_idx = int(selected_option_index)
        if not (0 <= opt_idx < len(target["options"])):
            raise ValueError("selected_option_index out of range.")
        submitted_repr = target["options"][opt_idx]
        is_correct = opt_idx == int(target["correct_option_index"])

    return {
        "question_id": qid,
        "language": target["language"],
        "topic": target["topic"],
        "difficulty": target["difficulty"],
        "submitted_answer": submitted_repr,
        "is_correct": bool(is_correct),
        "correct_option_index": int(target["correct_option_index"]),
        "expected_output": target["expected_output"],
        "explanation": target["explanation"],
    }


def get_topic_accuracy_stats(
    student_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Return saved attempt counts and accuracy percentages grouped by topic for `student_id`."""
    sid = str(student_id or "default_student").strip() or "default_student"
    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_output_prediction_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                topic,
                COUNT(*) AS attempts,
                SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) AS correct_count
            FROM output_prediction_attempts
            WHERE student_id = ?
            GROUP BY topic
            """,
            (sid,),
        )
        rows = {
            str(r[0]): {
                "attempts": int(r[1] or 0),
                "correct": int(r[2] or 0),
            }
            for r in cursor.fetchall()
        }

        topics_summary: List[Dict[str, Any]] = []
        total_attempts = 0
        total_correct = 0
        for topic_id in ALLOWED_TOPICS:
            entry = rows.get(topic_id, {"attempts": 0, "correct": 0})
            attempts = entry["attempts"]
            correct = entry["correct"]
            total_attempts += attempts
            total_correct += correct
            pct = round((correct / attempts) * 100, 1) if attempts > 0 else 0.0
            topics_summary.append(
                {
                    "topic": topic_id,
                    "label": TOPIC_LABELS[topic_id],
                    "attempts": attempts,
                    "correct": correct,
                    "accuracy_pct": pct,
                }
            )

        overall_pct = round((total_correct / total_attempts) * 100, 1) if total_attempts > 0 else 0.0
        return {
            "student_id": sid,
            "total_attempts": total_attempts,
            "total_correct": total_correct,
            "overall_accuracy_pct": overall_pct,
            "topics": topics_summary,
        }
    finally:
        if close_after:
            conn.close()


def record_attempt_and_score(
    student_id: str,
    question_id: str,
    *,
    selected_option_index: Optional[int] = None,
    typed_answer: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
    data_path: str = DEFAULT_BANK_PATH,
) -> Dict[str, Any]:
    """
    Evaluate an answer without executing code, save the attempt for `student_id`,
    and return feedback + explanation + updated topic accuracy statistics.
    """
    sid = str(student_id or "default_student").strip() or "default_student"
    evaluation = evaluate_submission(
        question_id,
        selected_option_index=selected_option_index,
        typed_answer=typed_answer,
        data_path=data_path,
    )

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_output_prediction_table(conn)
        cursor = conn.cursor()
        attempt_id = f"op_{uuid.uuid4().hex[:12]}"
        created_at = datetime.now(timezone.utc).isoformat()
        cursor.execute(
            """
            INSERT INTO output_prediction_attempts (
                id, student_id, question_id, language, topic, difficulty, submitted_answer, is_correct, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                attempt_id,
                sid,
                evaluation["question_id"],
                evaluation["language"],
                evaluation["topic"],
                evaluation["difficulty"],
                evaluation["submitted_answer"][:500],
                1 if evaluation["is_correct"] else 0,
                created_at,
            ),
        )
        conn.commit()
        stats = get_topic_accuracy_stats(sid, conn=conn)
        return {
            "attempt_id": attempt_id,
            **evaluation,
            "stats": stats,
        }
    finally:
        if close_after:
            conn.close()
