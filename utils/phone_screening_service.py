"""
5-Minute Phone Screening Simulator Service (#2229)
==================================================
Loads curated first-round recruiter screening prompts and quiet-call checklist
items, persists quiet-call checklist progress per student/guest session, and
scores text or voice transcript responses deterministically on clarity,
brevity, and professionalism.
"""

from __future__ import annotations

import copy
import json
import re
import sqlite3
from collections.abc import MutableMapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from db.connection import get_connection as get_db_connection

DATA_FILE_PATH = Path(__file__).resolve().parent.parent / "data" / "phone_screening_questions.json"
MAX_SCREENING_SECONDS = 300

_CASUAL_OR_SLANG_PATTERNS = (
    r"\bbro\b",
    r"\bdude\b",
    r"\bidk\b",
    r"\btbh\b",
    r"\blol\b",
    r"\bgonna\b",
    r"\bwanna\b",
    r"\bgotta\b",
    r"\bwhatever\b",
    r"\byeah\s+sure\b",
    r"\bchill\b",
)

_NEGATIVE_TONE_PATTERNS = (
    r"\bhate\s+my\b",
    r"\btoxic\b",
    r"\bdesperate\b",
    r"\banything\s+is\s+fine\b",
    r"\bjust\s+need\s+(?:a\s+)?job\b",
    r"\bdon'?t\s+care\b",
)

_FILLER_RE = re.compile(r"\b(?:um+|uh+|er+|ah+|like|basically|actually)\b", re.IGNORECASE)
_VAGUE_ONLY_RE = re.compile(
    r"^(?:yes|no|ok|okay|sure|fine|maybe|nothing|anything|anywhere|flexible|idk|na|n/a)\.?$",
    re.IGNORECASE,
)


class PhoneScreeningError(ValueError):
    """Raised on invalid dataset or screening evaluation payload."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_progress_table(cursor: sqlite3.Cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS phone_screening_progress (
            student_id TEXT PRIMARY KEY,
            checklist_json TEXT NOT NULL DEFAULT '[]',
            last_session_json TEXT NOT NULL DEFAULT '{}',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def load_phone_screening_dataset(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load and validate curated screening questions and quiet-call checklist."""
    target = Path(data_path) if data_path else DATA_FILE_PATH
    if not target.is_file():
        raise PhoneScreeningError(f"Phone screening data file not found: {target}")
    raw = json.loads(target.read_text(encoding="utf-8"))

    questions = raw.get("questions") or []
    checklist = raw.get("quiet_call_checklist") or []
    max_duration = int(raw.get("max_duration_seconds") or MAX_SCREENING_SECONDS)

    if not (6 <= len(questions) <= 8):
        raise PhoneScreeningError(
            f"Phone screening must define 6 to 8 questions, found {len(questions)}."
        )
    if max_duration > MAX_SCREENING_SECONDS:
        raise PhoneScreeningError(
            f"max_duration_seconds must be <= {MAX_SCREENING_SECONDS}, found {max_duration}."
        )
    if not checklist:
        raise PhoneScreeningError("quiet_call_checklist must not be empty.")

    return copy.deepcopy(raw)


def _find_question(question_id: str, dataset: Dict[str, Any]) -> Dict[str, Any]:
    target_id = str(question_id or "").strip().lower()
    for q in dataset.get("questions") or []:
        if str(q.get("id", "")).strip().lower() == target_id:
            return q
    raise PhoneScreeningError(f"Unknown phone screening question: {question_id!r}")


def _score_clarity(answer: str, question: Dict[str, Any]) -> Tuple[int, str, List[str]]:
    lower = answer.lower()
    cues = [str(c).lower() for c in question.get("expected_cues") or []]
    matched_cues = [
        c for c in cues if re.search(rf"(?<![a-z0-9]){re.escape(c)}(?![a-z0-9])", lower)
    ]
    words = answer.split()

    if not answer.strip():
        return 1, "No response provided. State your concrete availability, preference, or background.", []
    if _VAGUE_ONLY_RE.match(answer.strip()) or len(words) < 5:
        return (
            3,
            "Too vague for a recruiter phone screen — add specific dates, location, or concrete context.",
            matched_cues,
        )

    score = 5
    if len(matched_cues) >= 2:
        score += 4
    elif len(matched_cues) == 1:
        score += 2
    if len(words) >= 12 and any(ch in answer for ch in (".", ",", ";")):
        score += 1
    score = max(1, min(10, score))

    if score >= 8:
        msg = "Clear, direct answer covering the concrete logistics the recruiter asked for."
    elif score >= 6:
        msg = "Mostly clear; adding a specific timeline, range, or example makes it sharper."
    else:
        msg = "Unclear fit or missing key specifics — directly address the prompt's main question."
    return score, msg, matched_cues


def _score_brevity(words: List[str], duration_seconds: Optional[int]) -> Tuple[int, str]:
    wc = len(words)
    if wc == 0:
        return 1, "Provide a concise 20–55 word answer tailored to a 5-minute call."
    if wc < 8:
        return 4, f"Too terse ({wc} words). Aim for 18–55 words so you answer completely without trailing questions."
    if wc <= 15:
        return 7, f"Very concise ({wc} words); ensure you included key details (date/location/reason)."
    if wc <= 65:
        if duration_seconds is not None and duration_seconds > 60:
            return 8, f"Tight phrasing ({wc} words), though spoken pacing took {duration_seconds}s — aim under 45s."
        return 10, f"Ideal phone-screen brevity ({wc} words) — crisp and respects the 5-minute call window."
    if wc <= 95:
        return 7, f"Slightly wordy ({wc} words). Trim extra background to stay under ~45 seconds."
    return 4, f"Too long for a first-round phone screen ({wc} words). Cut filler and stick to 2–3 sentences."


def _score_professionalism(answer: str) -> Tuple[int, str]:
    if not answer.strip():
        return 2, "Respond politely with complete sentences even for short logistics checks."

    lower = answer.lower()
    casual_hits = sum(1 for pat in _CASUAL_OR_SLANG_PATTERNS if re.search(pat, lower))
    negative_hits = sum(1 for pat in _NEGATIVE_TONE_PATTERNS if re.search(pat, lower))
    filler_hits = len(_FILLER_RE.findall(answer))

    score = 9
    if casual_hits:
        score -= min(4, casual_hits * 2)
    if negative_hits:
        score -= min(4, negative_hits * 3)
    if filler_hits >= 3:
        score -= 2
    elif filler_hits >= 1:
        score -= 1
    if answer.strip()[0].islower() and len(answer.split()) >= 5:
        # Minor polish deduction for casual lowercase run-on in typed responses
        score -= 0
    if re.search(r"\b(please|thank|happy to|open to|comfortable|available|excited|looking forward)\b", lower):
        score += 1

    score = max(1, min(10, score))

    notes: List[str] = []
    if casual_hits:
        notes.append("Avoid slang or overly casual phrases ('bro', 'idk', 'gonna', 'whatever').")
    if negative_hits:
        notes.append("Replace dismissive phrases ('anything is fine', 'don't care') with positive framing.")
    if filler_hits >= 2:
        notes.append(f"Reduce verbal fillers ({filler_hits} detected, e.g., 'um', 'like', 'basically').")
    if not notes:
        if score >= 9:
            return score, "Courteous, composed, and recruiter-ready tone."
        return score, "Professional tone; a brief polite opener/closer lifts warmth further."
    return score, " ".join(notes)


def evaluate_screening_answer(
    question_id: str,
    answer_text: str,
    *,
    duration_seconds: Optional[int] = None,
    mode: str = "text",
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Evaluate one phone-screen response across clarity, brevity, and professionalism."""
    dataset = load_phone_screening_dataset(data_path)
    question = _find_question(question_id, dataset)
    clean_answer = re.sub(r"\s+", " ", str(answer_text or "")).strip()
    clean_mode = "voice" if str(mode or "").strip().lower() == "voice" else "text"
    words = clean_answer.split() if clean_answer else []

    clarity_score, clarity_feedback, matched_cues = _score_clarity(clean_answer, question)
    brevity_score, brevity_feedback = _score_brevity(words, duration_seconds)
    prof_score, prof_feedback = _score_professionalism(clean_answer)
    overall = round((clarity_score + brevity_score + prof_score) / 3.0, 1)

    return {
        "question_id": question["id"],
        "topic": question.get("topic", ""),
        "mode": clean_mode,
        "answer_text": clean_answer,
        "word_count": len(words),
        "duration_seconds": duration_seconds,
        "clarity_score": clarity_score,
        "clarity_feedback": clarity_feedback,
        "brevity_score": brevity_score,
        "brevity_feedback": brevity_feedback,
        "professionalism_score": prof_score,
        "professionalism_feedback": prof_feedback,
        "overall_score": overall,
        "matched_cues": matched_cues,
        "tip": question.get("tip", ""),
        "sample_strong_answer": question.get("sample_strong_answer", ""),
    }


def evaluate_full_screening(
    answers: List[Dict[str, Any]],
    *,
    total_elapsed_seconds: int = 0,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Evaluate a complete phone screening run across all submitted answers."""
    dataset = load_phone_screening_dataset(data_path)
    questions = dataset["questions"]
    max_sec = int(dataset.get("max_duration_seconds") or MAX_SCREENING_SECONDS)
    elapsed = max(0, int(total_elapsed_seconds or 0))

    if not isinstance(answers, list) or not answers:
        raise PhoneScreeningError("At least one screening answer must be submitted.")

    per_question: List[Dict[str, Any]] = []
    modes_used = set()
    for item in answers:
        qid = str(item.get("question_id") or "").strip()
        ans = str(item.get("answer_text") or "")
        dur = item.get("duration_seconds")
        dur_int = int(dur) if dur is not None and str(dur).strip() != "" else None
        mode = str(item.get("mode") or "text")
        scored = evaluate_screening_answer(
            qid,
            ans,
            duration_seconds=dur_int,
            mode=mode,
            data_path=data_path,
        )
        per_question.append(scored)
        modes_used.add(scored["mode"])

    count = len(per_question)
    avg_clarity = round(sum(r["clarity_score"] for r in per_question) / count, 1)
    avg_brevity = round(sum(r["brevity_score"] for r in per_question) / count, 1)
    avg_prof = round(sum(r["professionalism_score"] for r in per_question) / count, 1)
    overall = round((avg_clarity + avg_brevity + avg_prof) / 3.0, 1)
    within_budget = elapsed <= max_sec

    strengths: List[str] = []
    improvements: List[str] = []

    if avg_clarity >= 7.5:
        strengths.append("Clear specifics on availability, location, and expectations.")
    else:
        improvements.append("Clarity: Give concrete dates, city preferences, and crisp skill fit.")

    if avg_brevity >= 7.5:
        strengths.append("Brevity: Answers fit a tight 5-minute recruiter screening format.")
    else:
        improvements.append("Brevity: Aim for 20–55 words per answer so all questions fit cleanly in 5 minutes.")

    if avg_prof >= 8.0:
        strengths.append("Professionalism: Courteous, direct, and composed tone throughout.")
    else:
        improvements.append("Professionalism: Avoid casual slang, filler words, or indifferent phrasing.")

    if not within_budget:
        improvements.append(
            f"Pacing: Total time ({elapsed}s) exceeded the 5-minute ({max_sec}s) target."
        )

    return {
        "completed_at": _utc_now_iso(),
        "answered_count": count,
        "total_questions": len(questions),
        "total_elapsed_seconds": elapsed,
        "max_duration_seconds": max_sec,
        "within_five_minutes": within_budget,
        "modes_used": sorted(modes_used),
        "clarity_score": avg_clarity,
        "brevity_score": avg_brevity,
        "professionalism_score": avg_prof,
        "overall_score": overall,
        "strengths": strengths,
        "improvements": improvements,
        "per_question": per_question,
    }


def _read_db_progress(student_id: str) -> Tuple[List[str], Optional[Dict[str, Any]]]:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_progress_table(cursor)
        cursor.execute(
            "SELECT checklist_json, last_session_json FROM phone_screening_progress WHERE student_id = ?",
            (student_id,),
        )
        row = cursor.fetchone()
    if not row:
        return [], None
    try:
        checked = json.loads(row["checklist_json"] or "[]")
    except Exception:
        checked = []
    try:
        last_session = json.loads(row["last_session_json"] or "{}") or None
    except Exception:
        last_session = None
    return (checked if isinstance(checked, list) else []), (
        last_session if isinstance(last_session, dict) and last_session else None
    )


def _write_db_progress(
    student_id: str,
    checked_ids: List[str],
    last_session: Optional[Dict[str, Any]],
) -> None:
    now = _utc_now_iso()
    chk_json = json.dumps(checked_ids)
    sess_json = json.dumps(last_session or {})
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_progress_table(cursor)
        cursor.execute(
            """
            INSERT INTO phone_screening_progress (student_id, checklist_json, last_session_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(student_id) DO UPDATE SET
                checklist_json = excluded.checklist_json,
                last_session_json = excluded.last_session_json,
                updated_at = excluded.updated_at
            """,
            (student_id, chk_json, sess_json, now),
        )
        conn.commit()


def get_screening_progress(
    *,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Return full screening config, enriched quiet-call checklist with saved state, and last run."""
    dataset = load_phone_screening_dataset(data_path)
    valid_ids = {item["id"] for item in dataset["quiet_call_checklist"]}

    checked_raw: List[str] = []
    last_session: Optional[Dict[str, Any]] = None

    if student_id:
        checked_raw, last_session = _read_db_progress(str(student_id).strip())
    elif session_store is not None:
        checked_raw = list(session_store.get("phone_screening_checklist") or [])
        last_session = session_store.get("phone_screening_last_session")

    checked_set = {str(cid) for cid in checked_raw if str(cid) in valid_ids}
    enriched_checklist = [
        {
            "id": item["id"],
            "label": item["label"],
            "checked": item["id"] in checked_set,
        }
        for item in dataset["quiet_call_checklist"]
    ]
    checked_count = sum(1 for item in enriched_checklist if item["checked"])

    return {
        "max_duration_seconds": int(dataset.get("max_duration_seconds") or MAX_SCREENING_SECONDS),
        "recommended_seconds_per_question": int(dataset.get("recommended_seconds_per_question") or 40),
        "questions": dataset["questions"],
        "quiet_call_checklist": enriched_checklist,
        "checked_ids": sorted(checked_set),
        "checked_count": checked_count,
        "total_checklist_count": len(enriched_checklist),
        "checklist_ready": checked_count == len(enriched_checklist),
        "last_session": last_session,
    }


def save_checklist_progress(
    checked_ids: List[str],
    *,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Persist ticked quiet-call checklist item IDs and return refreshed state."""
    dataset = load_phone_screening_dataset(data_path)
    valid_order = [item["id"] for item in dataset["quiet_call_checklist"]]
    valid_set = set(valid_order)
    incoming = {str(x).strip() for x in (checked_ids or []) if str(x).strip() in valid_set}
    cleaned = [cid for cid in valid_order if cid in incoming]

    if student_id:
        _, prev_session = _read_db_progress(str(student_id).strip())
        _write_db_progress(str(student_id).strip(), cleaned, prev_session)
    if session_store is not None:
        session_store["phone_screening_checklist"] = cleaned

    return get_screening_progress(
        student_id=student_id,
        session_store=session_store,
        data_path=data_path,
    )


def save_screening_session_result(
    summary: Dict[str, Any],
    *,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    data_path: Optional[Path] = None,
) -> None:
    """Persist latest screening evaluation summary while preserving checklist progress."""
    if student_id:
        prev_checked, _ = _read_db_progress(str(student_id).strip())
        _write_db_progress(str(student_id).strip(), prev_checked, summary)
    if session_store is not None:
        session_store["phone_screening_last_session"] = summary
