"""
Workplace & Recruiter Email Writing Practice Service (#2216).

Loads 10+ curated recruiter and workplace email scenarios, enforces strict
subject/draft length limits with clear validation errors, evaluates drafts
across five criteria (subject_line, tone, length, structure, politeness) via
AI (with deterministic fallback), returns a separate suggested improved version
WITHOUT overwriting the student's draft, and stores attempts for comparison.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from db.connection import get_connection
from utils.input_validator import HTML_TAGS_REGEX, ValidationError

logger = logging.getLogger(__name__)

EMAIL_SCENARIOS_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "email_writing_scenarios.json"
)

FEEDBACK_AREAS = ("subject_line", "tone", "length", "structure", "politeness")

MAX_SUBJECT_LEN = 160
MIN_SUBJECT_LEN = 3
MAX_BODY_LEN = 2500
MIN_BODY_LEN = 15

_CASUAL_SLANG_RE = re.compile(
    r"\b(?:plz|pls|thx|u|ur|btw|asap|urgent!!|demanding|hey guys|gonna|wanna)\b",
    re.IGNORECASE,
)
_GREETING_RE = re.compile(
    r"^\s*(?:dear|hi|hello|good\s+(?:morning|afternoon|evening)|respected)\b",
    re.IGNORECASE,
)
_SIGN_OFF_RE = re.compile(
    r"\b(?:regards|sincerely|thank you|thanks|best|warmly)\b",
    re.IGNORECASE,
)
_POLITE_MARKER_RE = re.compile(
    r"\b(?:please|thank|appreciate|grateful|kindly|apologize|sorry|excuse|sincerely|respectfully|regards|could\s+you|would\s+it\s+be\s+possible)\b",
    re.IGNORECASE,
)


class EmailPracticeDataError(ValueError):
    """Raised when curated email practice scenarios fail schema validation."""


@lru_cache(maxsize=4)
def _cached_load_scenarios(resolved_path: str) -> Dict[str, Any]:
    target = Path(resolved_path)
    if not target.exists():
        raise EmailPracticeDataError(f"Email writing scenarios file not found: {target}")
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise EmailPracticeDataError(f"Invalid JSON in {target}: {exc}") from exc

    scenarios = payload.get("scenarios") if isinstance(payload, dict) else None
    if not isinstance(scenarios, list) or len(scenarios) < 10:
        raise EmailPracticeDataError("Scenario file must define at least 10 scenarios.")

    seen = set()
    for item in scenarios:
        if not isinstance(item, dict):
            raise EmailPracticeDataError("Each scenario entry must be a JSON object.")
        sid = str(item.get("id") or "").strip()
        if not sid or sid in seen:
            raise EmailPracticeDataError(f"Missing or duplicate scenario id: {sid!r}")
        seen.add(sid)
        for req in ("title", "category", "difficulty", "recipient", "prompt", "model_subject", "model_body"):
            if not str(item.get(req) or "").strip():
                raise EmailPracticeDataError(f"Scenario {sid!r} missing required field {req!r}")
    return payload


def load_email_scenarios(data_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Loads validated curated recruiter/workplace email scenarios."""
    target = str((Path(data_path) if data_path else EMAIL_SCENARIOS_PATH).resolve())
    return [dict(s) for s in _cached_load_scenarios(target)["scenarios"]]


def ensure_email_writing_schema(conn: Optional[sqlite3.Connection] = None) -> None:
    """Ensures `email_writing_attempts` table and index exist."""
    if conn is None:
        with get_connection() as managed_conn:
            ensure_email_writing_schema(managed_conn)
        return

    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS email_writing_attempts (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            scenario_id TEXT NOT NULL,
            scenario_title TEXT NOT NULL,
            attempt_number INTEGER NOT NULL DEFAULT 1,
            student_subject TEXT NOT NULL,
            student_body TEXT NOT NULL,
            overall_score INTEGER NOT NULL DEFAULT 0,
            scores_json TEXT NOT NULL DEFAULT '{}',
            feedback_json TEXT NOT NULL DEFAULT '{}',
            suggested_subject TEXT NOT NULL DEFAULT '',
            suggested_body TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_ew_attempts_student_scenario "
        "ON email_writing_attempts(student_id, scenario_id, created_at DESC)"
    )
    conn.commit()


def _sanitize_draft_field(
    raw_val: Any,
    field_name: str,
    label: str,
    min_len: int,
    max_len: int,
    preserve_newlines: bool = False,
) -> str:
    raw = "" if raw_val is None else str(raw_val).strip()
    if len(raw) > max_len:
        raise ValidationError(
            f"{label} exceeds the {max_len:,}-character limit (got {len(raw):,} characters). Please shorten your draft so recipients can scan it easily.",
            {field_name: f"Maximum length is {max_len:,} characters."},
        )
    cleaned = HTML_TAGS_REGEX.sub("", raw).replace("<", "").replace(">", "")
    if preserve_newlines:
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.replace("\r\n", "\n").split("\n")]
        cleaned = "\n".join(lines).strip()
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    else:
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

    if len(cleaned) < min_len:
        raise ValidationError(
            f"{label} must be at least {min_len} characters.",
            {field_name: f"Enter at least {min_len} characters."},
        )
    return cleaned


def _heuristic_evaluate_email(
    scenario: Dict[str, Any],
    subject: str,
    body: str,
) -> Dict[str, Any]:
    """
    Deterministic 5-area evaluator covering Subject Line, Tone, Length, Structure,
    and Politeness plus a polished suggested improvement.
    """
    subj_lower = subject.lower()
    body_lower = body.lower()
    words = body.split()
    word_count = len(words)
    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]

    # 1. Subject line
    generic_subjects = {"hi", "hello", "hey", "email", "question", "update", "help", "urgent", "regarding"}
    subj_words = [w for w in re.findall(r"[a-zA-Z0-9]+", subj_lower)]
    subj_score = 45
    if subj_lower not in generic_subjects and len(subj_words) >= 3:
        subj_score += 35
    if 15 <= len(subject) <= 95:
        subj_score += 15
    subj_score = max(20, min(98, subj_score))
    if subj_score >= 80:
        subj_fb = "Clear, specific subject line that communicates the topic and context at a glance."
    elif len(subj_words) < 3 or subj_lower in generic_subjects:
        subj_fb = "Subject line is too vague; include the action, role, or company so recruiters can triage quickly."
    else:
        subj_fb = "Good start on the subject line; make it more concise with explicit context (e.g., role or request type)."

    # 2. Tone
    slang_hits = _CASUAL_SLANG_RE.findall(body) + _CASUAL_SLANG_RE.findall(subject)
    all_caps_words = [w for w in words if len(w) >= 4 and w.isupper() and w.isalpha()]
    tone_score = 88 - min(45, len(slang_hits) * 18) - min(20, len(all_caps_words) * 10)
    if body.count("!") >= 3:
        tone_score -= 10
    tone_score = max(20, min(98, tone_score))
    if slang_hits or all_caps_words:
        tone_fb = "Tone reads too casual or demanding in places; replace shorthand/slang or uppercase emphasis with calm professional phrasing."
    else:
        tone_fb = "Professional, composed tone suited to recruiter and workplace correspondence."

    # 3. Length
    if 45 <= word_count <= 220:
        length_score = 90
        length_fb = f"Ideal concise length ({word_count} words)—easy for busy hiring managers and recruiters to read in under a minute."
    elif word_count < 45:
        length_score = max(35, 50 + word_count // 2)
        length_fb = f"Draft is quite brief ({word_count} words); add brief context and a concrete next step."
    else:
        length_score = max(45, 90 - min(40, (word_count - 220) // 6))
        length_fb = f"Draft is a bit long ({word_count} words); trim extra detail under ~180 words for higher recruiter readability."

    # 4. Structure
    has_greeting = bool(_GREETING_RE.search(body))
    has_signoff = bool(_SIGN_OFF_RE.search(body[-120:] if len(body) > 120 else body))
    struct_score = 30 + (25 if has_greeting else 0) + (25 if has_signoff else 0) + (20 if len(paragraphs) >= 2 else 8)
    struct_score = max(20, min(98, struct_score))
    missing_parts = []
    if not has_greeting:
        missing_parts.append("a clear greeting")
    if len(paragraphs) < 2:
        missing_parts.append("short paragraph breaks separating context from your ask")
    if not has_signoff:
        missing_parts.append("a formal closing sign-off")
    if not missing_parts:
        struct_fb = "Well-structured layout with clear greeting, focused body paragraphs, and clean sign-off."
    else:
        struct_fb = f"Structure could be clearer: add {', '.join(missing_parts)}."

    # 5. Politeness
    polite_hits = len(_POLITE_MARKER_RE.findall(body))
    polite_score = max(25, min(98, 42 + min(52, polite_hits * 18) - min(20, len(slang_hits) * 10)))
    if polite_hits >= 2 and not slang_hits:
        polite_fb = "Polite, appreciative phrasing with respectful requests rather than demands."
    else:
        polite_fb = "Add warm appreciative framing (e.g., thanking the recipient and phrasing requests with 'Would it be possible...' or 'Could you kindly...')."

    scores = {
        "subject_line": subj_score,
        "tone": tone_score,
        "length": length_score,
        "structure": struct_score,
        "politeness": polite_score,
    }
    overall = int(round(sum(scores.values()) / len(scores)))

    return {
        "overall_score": overall,
        "scores": scores,
        "feedback": {
            "subject_line": subj_fb,
            "tone": tone_fb,
            "length": length_fb,
            "structure": struct_fb,
            "politeness": polite_fb,
        },
        "suggested_subject": scenario["model_subject"],
        "suggested_body": scenario["model_body"],
        "is_fallback": True,
    }


def submit_email_practice_attempt(
    *,
    student_id: str,
    scenario_id: str,
    subject: Any,
    body: Any,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Validates, evaluates (AI + deterministic fallback), and persists a student's
    email writing attempt while keeping their original subject/body intact.
    """
    sid = str(student_id or "").strip() or "default_student"
    sc_id = str(scenario_id or "").strip()
    if not sc_id:
        raise ValidationError("scenario_id is required.")

    scenarios = load_email_scenarios(data_path=data_path)
    scenario = next((s for s in scenarios if s["id"] == sc_id), None)
    if not scenario:
        raise KeyError(f"Email scenario '{sc_id}' not found.")

    clean_subject = _sanitize_draft_field(
        subject, "subject", "Subject line", MIN_SUBJECT_LEN, MAX_SUBJECT_LEN, preserve_newlines=False
    )
    clean_body = _sanitize_draft_field(
        body, "body", "Email draft body", MIN_BODY_LEN, MAX_BODY_LEN, preserve_newlines=True
    )

    ai_eval: Optional[Dict[str, Any]] = None
    try:
        from utils.gemini import generate_json_response

        sys_inst = (
            "You are a career coach evaluating a student's recruiter or workplace email draft. "
            "Return strict JSON with keys: overall_score (0-100), scores ({subject_line, tone, length, structure, politeness}), "
            "feedback ({subject_line, tone, length, structure, politeness}), suggested_subject (string), "
            "and suggested_body (string). NEVER omit any of the 5 feedback areas."
        )
        prompt = (
            f"Scenario: {scenario['title']} ({scenario['category']})\n"
            f"Prompt: {scenario['prompt']}\n\n"
            f"Student Subject: {clean_subject}\n"
            f"Student Body:\n{clean_body}\n"
        )
        parsed = generate_json_response(
            system_instruction=sys_inst,
            prompt=prompt,
            feature="email_writing_practice",
        )
        if (
            isinstance(parsed, dict)
            and isinstance(parsed.get("feedback"), dict)
            and isinstance(parsed.get("scores"), dict)
            and all(k in parsed["feedback"] for k in FEEDBACK_AREAS)
            and str(parsed.get("suggested_body") or "").strip()
        ):
            sc = {
                k: max(0, min(100, int(round(float(parsed["scores"].get(k, 75))))))
                for k in FEEDBACK_AREAS
            }
            ov = max(0, min(100, int(round(float(parsed.get("overall_score", sum(sc.values()) / len(sc)))))))
            ai_eval = {
                "overall_score": ov,
                "scores": sc,
                "feedback": {k: str(parsed["feedback"][k]).strip() for k in FEEDBACK_AREAS},
                "suggested_subject": str(parsed.get("suggested_subject") or scenario["model_subject"]).strip(),
                "suggested_body": str(parsed["suggested_body"]).strip(),
                "is_fallback": False,
            }
    except Exception as exc:
        logger.info("Using deterministic email writing evaluation fallback (%s)", exc)

    evaluation = ai_eval or _heuristic_evaluate_email(scenario, clean_subject, clean_body)
    attempt_id = f"ewa-{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        ensure_email_writing_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COALESCE(MAX(attempt_number), 0) AS max_num FROM email_writing_attempts "
            "WHERE student_id = ? AND scenario_id = ?",
            (sid, sc_id),
        )
        row = cursor.fetchone()
        attempt_number = int(row["max_num"] if row else 0) + 1

        cursor.execute(
            """
            INSERT INTO email_writing_attempts (
                id, student_id, scenario_id, scenario_title, attempt_number,
                student_subject, student_body, overall_score, scores_json,
                feedback_json, suggested_subject, suggested_body, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                attempt_id,
                sid,
                sc_id,
                scenario["title"],
                attempt_number,
                clean_subject,
                clean_body,
                evaluation["overall_score"],
                json.dumps(evaluation["scores"]),
                json.dumps(evaluation["feedback"]),
                evaluation["suggested_subject"],
                evaluation["suggested_body"],
                now,
            ),
        )
        conn.commit()

    return {
        "attempt_id": attempt_id,
        "attempt_number": attempt_number,
        "scenario_id": sc_id,
        "scenario_title": scenario["title"],
        "student_subject": clean_subject,
        "student_body": clean_body,
        "word_count": len(clean_body.split()),
        "char_count": len(clean_body),
        "created_at": now,
        **evaluation,
    }


def _format_attempt(row: sqlite3.Row) -> Dict[str, Any]:
    rec = dict(row)
    try:
        scores = json.loads(rec.pop("scores_json", "{}") or "{}")
    except Exception:
        scores = {}
    try:
        feedback = json.loads(rec.pop("feedback_json", "{}") or "{}")
    except Exception:
        feedback = {}

    return {
        "attempt_id": rec["id"],
        "student_id": rec["student_id"],
        "scenario_id": rec["scenario_id"],
        "scenario_title": rec["scenario_title"],
        "attempt_number": int(rec["attempt_number"]),
        "student_subject": rec["student_subject"],
        "student_body": rec["student_body"],
        "overall_score": int(rec["overall_score"]),
        "scores": scores,
        "feedback": feedback,
        "suggested_subject": rec["suggested_subject"],
        "suggested_body": rec["suggested_body"],
        "created_at": rec["created_at"],
    }


def list_email_attempts(
    student_id: str,
    scenario_id: Optional[str] = None,
    limit: int = 30,
) -> List[Dict[str, Any]]:
    """Lists saved email writing attempts for the student, newest first."""
    sid = str(student_id or "").strip() or "default_student"
    safe_limit = max(1, min(100, int(limit or 30)))
    with get_connection() as conn:
        ensure_email_writing_schema(conn)
        cursor = conn.cursor()
        if scenario_id and str(scenario_id).strip():
            cursor.execute(
                """
                SELECT * FROM email_writing_attempts
                WHERE student_id = ? AND scenario_id = ?
                ORDER BY attempt_number DESC, created_at DESC LIMIT ?
                """,
                (sid, str(scenario_id).strip(), safe_limit),
            )
        else:
            cursor.execute(
                """
                SELECT * FROM email_writing_attempts
                WHERE student_id = ?
                ORDER BY created_at DESC LIMIT ?
                """,
                (sid, safe_limit),
            )
        return [_format_attempt(r) for r in cursor.fetchall()]


def compare_email_attempts(
    student_id: str,
    attempt_a_id: str,
    attempt_b_id: str,
) -> Dict[str, Any]:
    """Compares two saved email attempts side by side across all five score criteria."""
    sid = str(student_id or "").strip() or "default_student"
    with get_connection() as conn:
        ensure_email_writing_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM email_writing_attempts WHERE student_id = ? AND id IN (?, ?)",
            (sid, str(attempt_a_id).strip(), str(attempt_b_id).strip()),
        )
        rows = {_r["id"]: _format_attempt(_r) for _r in cursor.fetchall()}

    if attempt_a_id not in rows or attempt_b_id not in rows:
        raise KeyError("Both attempts must exist and belong to the current student.")

    first = rows[attempt_a_id]
    second = rows[attempt_b_id]
    deltas = {
        k: int(second["scores"].get(k, 0)) - int(first["scores"].get(k, 0))
        for k in FEEDBACK_AREAS
    }
    return {
        "attempt_a": first,
        "attempt_b": second,
        "overall_delta": int(second["overall_score"]) - int(first["overall_score"]),
        "criteria_deltas": deltas,
    }
