"""
Full-Length Multi-Section Company-Pattern Mock Online Assessment Service (#1217)
=================================================================================
Builds multi-section timed mock assessments directly from existing question banks
(`data/aptitude_questions.json` and `data/skill_verification_quizzes.json`)
following a company's assessment pattern or a generic campus OA template.

Enforces:
- Pattern-level rules (`allow_pause`, `allow_back_navigation`, per-section timers).
- Answers remain browser-side until final submission.
- Private per-user attempt persistence (`student_id` isolation on all reads/writes).
"""

from __future__ import annotations

import json
import os
import random
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
DEFAULT_APTITUDE_BANK = os.path.join(DATA_DIR, "aptitude_questions.json")
DEFAULT_SKILL_QUIZ_BANK = os.path.join(DATA_DIR, "skill_verification_quizzes.json")

COMPANY_ASSESSMENT_PATTERNS: Dict[str, Dict[str, Any]] = {
    "generic_oa": {
        "pattern_id": "generic_oa",
        "company_name": "Generic Campus OA",
        "title": "Generic Campus Online Assessment",
        "description": "Balanced practice OA across Quantitative Aptitude, Logical Reasoning, DSA, and SQL.",
        "allow_pause": True,
        "allow_back_navigation": True,
        "sections": [
            {
                "section_id": "quantitative",
                "title": "Quantitative Aptitude",
                "source_bank": "aptitude",
                "source_key": "quantitative",
                "question_count": 5,
                "duration_seconds": 300,
            },
            {
                "section_id": "logical",
                "title": "Logical Reasoning",
                "source_bank": "aptitude",
                "source_key": "logical",
                "question_count": 4,
                "duration_seconds": 240,
            },
            {
                "section_id": "dsa",
                "title": "DSA & Problem Solving",
                "source_bank": "skill_quiz",
                "source_key": "dsa",
                "question_count": 5,
                "duration_seconds": 300,
            },
            {
                "section_id": "sql",
                "title": "SQL & Database Fundamentals",
                "source_bank": "skill_quiz",
                "source_key": "sql",
                "question_count": 5,
                "duration_seconds": 300,
            },
        ],
    },
    "tcs": {
        "pattern_id": "tcs",
        "company_name": "TCS",
        "title": "TCS NQT Campus Assessment Pattern",
        "description": "Strict timed sections (no pausing or returning to closed sections): Numerical, Reasoning, DI, and Programming Logic.",
        "allow_pause": False,
        "allow_back_navigation": False,
        "sections": [
            {
                "section_id": "quantitative",
                "title": "Numerical Ability",
                "source_bank": "aptitude",
                "source_key": "quantitative",
                "question_count": 5,
                "duration_seconds": 300,
            },
            {
                "section_id": "logical",
                "title": "Reasoning Ability",
                "source_bank": "aptitude",
                "source_key": "logical",
                "question_count": 4,
                "duration_seconds": 240,
            },
            {
                "section_id": "data_interpretation",
                "title": "Data Interpretation",
                "source_bank": "aptitude",
                "source_key": "data_interpretation",
                "question_count": 4,
                "duration_seconds": 240,
            },
            {
                "section_id": "dsa",
                "title": "Programming Logic & DSA",
                "source_bank": "skill_quiz",
                "source_key": "dsa",
                "question_count": 5,
                "duration_seconds": 300,
            },
        ],
    },
    "amazon": {
        "pattern_id": "amazon",
        "company_name": "Amazon",
        "title": "Amazon SDE Online Assessment Pattern",
        "description": "Strict proctored pattern emphasizing DSA complexity, Data Interpretation, and Python fundamentals.",
        "allow_pause": False,
        "allow_back_navigation": False,
        "sections": [
            {
                "section_id": "dsa",
                "title": "Algorithmic & DSA Reasoning",
                "source_bank": "skill_quiz",
                "source_key": "dsa",
                "question_count": 8,
                "duration_seconds": 480,
            },
            {
                "section_id": "data_interpretation",
                "title": "Work-Style & Data Interpretation",
                "source_bank": "aptitude",
                "source_key": "data_interpretation",
                "question_count": 4,
                "duration_seconds": 240,
            },
            {
                "section_id": "python",
                "title": "Core Scripting & Debugging Logic",
                "source_bank": "skill_quiz",
                "source_key": "python",
                "question_count": 5,
                "duration_seconds": 300,
            },
        ],
    },
    "google": {
        "pattern_id": "google",
        "company_name": "Google",
        "title": "Google Online Assessment Pattern",
        "description": "Strict timed engineering OA (pause & back-navigation disabled) across DSA, Quantitative analysis, and Python.",
        "allow_pause": False,
        "allow_back_navigation": False,
        "sections": [
            {
                "section_id": "dsa",
                "title": "Algorithms & Data Structures",
                "source_bank": "skill_quiz",
                "source_key": "dsa",
                "question_count": 8,
                "duration_seconds": 480,
            },
            {
                "section_id": "quantitative",
                "title": "Quantitative Problem Solving",
                "source_bank": "aptitude",
                "source_key": "quantitative",
                "question_count": 5,
                "duration_seconds": 300,
            },
            {
                "section_id": "python",
                "title": "Systems & Python Engineering",
                "source_bank": "skill_quiz",
                "source_key": "python",
                "question_count": 5,
                "duration_seconds": 300,
            },
        ],
    },
    "infosys": {
        "pattern_id": "infosys",
        "company_name": "Infosys",
        "title": "Infosys Specialist Programmer / Campus OA",
        "description": "Practice-friendly multi-section assessment with pausing and free section switching enabled.",
        "allow_pause": True,
        "allow_back_navigation": True,
        "sections": [
            {
                "section_id": "quantitative",
                "title": "Mathematical Ability",
                "source_bank": "aptitude",
                "source_key": "quantitative",
                "question_count": 5,
                "duration_seconds": 300,
            },
            {
                "section_id": "logical",
                "title": "Logical & Analytical Reasoning",
                "source_bank": "aptitude",
                "source_key": "logical",
                "question_count": 4,
                "duration_seconds": 240,
            },
            {
                "section_id": "sql",
                "title": "Database Querying (SQL)",
                "source_bank": "skill_quiz",
                "source_key": "sql",
                "question_count": 5,
                "duration_seconds": 300,
            },
            {
                "section_id": "dsa",
                "title": "DSA Fundamentals",
                "source_bank": "skill_quiz",
                "source_key": "dsa",
                "question_count": 5,
                "duration_seconds": 300,
            },
        ],
    },
    "accenture": {
        "pattern_id": "accenture",
        "company_name": "Accenture",
        "title": "Accenture Cognitive & Technical OA",
        "description": "Cognitive aptitude plus Python and JavaScript technical checks; pause allowed, closed sections lock once finished.",
        "allow_pause": True,
        "allow_back_navigation": False,
        "sections": [
            {
                "section_id": "quantitative",
                "title": "Cognitive Numerical Ability",
                "source_bank": "aptitude",
                "source_key": "quantitative",
                "question_count": 4,
                "duration_seconds": 240,
            },
            {
                "section_id": "logical",
                "title": "Abstract & Logical Reasoning",
                "source_bank": "aptitude",
                "source_key": "logical",
                "question_count": 4,
                "duration_seconds": 240,
            },
            {
                "section_id": "python",
                "title": "Programming Logic (Python)",
                "source_bank": "skill_quiz",
                "source_key": "python",
                "question_count": 5,
                "duration_seconds": 300,
            },
            {
                "section_id": "javascript",
                "title": "Web & JavaScript Fundamentals",
                "source_bank": "skill_quiz",
                "source_key": "javascript",
                "question_count": 5,
                "duration_seconds": 300,
            },
        ],
    },
}


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def ensure_mock_assessment_table(conn: sqlite3.Connection) -> None:
    """Ensure `mock_assessment_attempts` table and index exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS mock_assessment_attempts (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            pattern_id TEXT NOT NULL,
            company_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_progress',
            allow_pause INTEGER NOT NULL DEFAULT 0,
            allow_back_navigation INTEGER NOT NULL DEFAULT 0,
            total_questions INTEGER NOT NULL DEFAULT 0,
            total_correct INTEGER NOT NULL DEFAULT 0,
            overall_score_pct REAL NOT NULL DEFAULT 0.0,
            total_time_used_seconds INTEGER NOT NULL DEFAULT 0,
            section_summary_json TEXT NOT NULL DEFAULT '[]',
            results_json TEXT NOT NULL DEFAULT '{}',
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            submitted_at TIMESTAMP
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_mock_assess_student "
        "ON mock_assessment_attempts(student_id, submitted_at DESC)"
    )
    conn.commit()


def _load_aptitude_questions(aptitude_bank_path: str = DEFAULT_APTITUDE_BANK) -> Dict[str, List[Dict[str, Any]]]:
    with open(aptitude_bank_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for q in payload.get("questions", []):
        sec = str(q.get("section") or "")
        grouped.setdefault(sec, []).append(
            {
                "id": str(q["id"]),
                "source_bank": "aptitude",
                "topic": str(q.get("topic") or "General"),
                "difficulty": str(q.get("difficulty") or "Medium"),
                "prompt": str(q["prompt"]),
                "options": list(q["options"]),
                "correct_index": int(q["correct_index"]),
                "explanation": str(q.get("explanation") or ""),
            }
        )
    return grouped


def _load_skill_quiz_questions(skill_bank_path: str = DEFAULT_SKILL_QUIZ_BANK) -> Dict[str, List[Dict[str, Any]]]:
    with open(skill_bank_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for skill_entry in payload.get("skills", []):
        skey = str(skill_entry.get("skill_key") or "").lower()
        qlist: List[Dict[str, Any]] = []
        for q in skill_entry.get("questions", []):
            qlist.append(
                {
                    "id": str(q["id"]),
                    "source_bank": "skill_quiz",
                    "topic": str(skill_entry.get("skill_name") or skey.upper()),
                    "difficulty": str(q.get("difficulty") or "medium").title(),
                    "prompt": str(q["question"]),
                    "options": list(q["options"]),
                    "correct_index": int(q["correct_index"]),
                    "explanation": str(q.get("explanation") or ""),
                }
            )
        grouped[skey] = qlist
    return grouped


def resolve_assessment_pattern(
    pattern_id: Optional[str] = None,
    company_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Resolve an assessment pattern by explicit ID or target company name cleanly."""
    clean_pid = str(pattern_id or "").strip().lower().replace(" ", "_")
    if clean_pid in COMPANY_ASSESSMENT_PATTERNS:
        return dict(COMPANY_ASSESSMENT_PATTERNS[clean_pid])

    clean_company = str(company_name or "").strip().lower()
    if clean_company:
        for key, pat in COMPANY_ASSESSMENT_PATTERNS.items():
            if clean_company == key or clean_company in pat["company_name"].lower():
                return dict(pat)

        base = dict(COMPANY_ASSESSMENT_PATTERNS["generic_oa"])
        base["company_name"] = str(company_name).strip()
        base["title"] = f"{str(company_name).strip()} Mock Online Assessment"
        return base

    return dict(COMPANY_ASSESSMENT_PATTERNS["generic_oa"])


def list_assessment_patterns() -> List[Dict[str, Any]]:
    """Return available company assessment patterns and generic OA templates with totals."""
    out: List[Dict[str, Any]] = []
    for pat in COMPANY_ASSESSMENT_PATTERNS.values():
        secs = pat["sections"]
        out.append(
            {
                "pattern_id": pat["pattern_id"],
                "company_name": pat["company_name"],
                "title": pat["title"],
                "description": pat["description"],
                "allow_pause": bool(pat["allow_pause"]),
                "allow_back_navigation": bool(pat["allow_back_navigation"]),
                "section_count": len(secs),
                "total_questions": sum(s["question_count"] for s in secs),
                "total_duration_seconds": sum(s["duration_seconds"] for s in secs),
                "sections": [
                    {
                        "section_id": s["section_id"],
                        "title": s["title"],
                        "question_count": s["question_count"],
                        "duration_seconds": s["duration_seconds"],
                    }
                    for s in secs
                ],
            }
        )
    return out


def validate_section_navigation(
    current_index: int,
    target_index: int,
    closed_indices: Set[int],
    allow_back_navigation: bool,
    total_sections: int,
) -> Tuple[bool, str]:
    """
    Deterministic section navigation rule validator:
    - Target index must be in range `0 .. total_sections - 1`.
    - Prevents navigating back into any closed section when `allow_back_navigation` is False.
    """
    if target_index < 0 or target_index >= total_sections:
        return (False, "Section index out of bounds.")
    if target_index == current_index:
        return (True, "")
    if not allow_back_navigation and target_index in closed_indices:
        return (False, "Returning to a closed section is disabled for this assessment pattern.")
    return (True, "")


def start_mock_assessment(
    student_id: str,
    *,
    pattern_id: Optional[str] = None,
    company_name: Optional[str] = None,
    aptitude_bank_path: str = DEFAULT_APTITUDE_BANK,
    skill_bank_path: str = DEFAULT_SKILL_QUIZ_BANK,
    conn: Optional[sqlite3.Connection] = None,
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Create a new timed multi-section mock assessment from existing question banks.
    Strips answers/explanations from the returned payload and stores only private
    attempt metadata so student answers live client-side until submission.
    """
    sid = str(student_id or "").strip()
    if not sid:
        raise ValueError("student_id is required to start a mock assessment.")

    pattern = resolve_assessment_pattern(pattern_id=pattern_id, company_name=company_name)
    apt_bank = _load_aptitude_questions(aptitude_bank_path)
    skill_bank = _load_skill_quiz_questions(skill_bank_path)
    rng = random.Random(seed)

    built_sections: List[Dict[str, Any]] = []
    answer_key_sections: List[Dict[str, Any]] = []
    total_questions = 0
    total_duration = 0

    for sec_idx, sec_cfg in enumerate(pattern["sections"]):
        src_bank = sec_cfg["source_bank"]
        src_key = sec_cfg["source_key"]
        pool = apt_bank.get(src_key, []) if src_bank == "aptitude" else skill_bank.get(src_key, [])
        count = min(int(sec_cfg["question_count"]), len(pool))
        if count <= 0:
            continue

        chosen = rng.sample(pool, count)
        duration_sec = int(sec_cfg["duration_seconds"])
        total_questions += count
        total_duration += duration_sec

        public_questions: List[Dict[str, Any]] = []
        stored_q_ids: List[str] = []
        for q_num, q in enumerate(chosen, start=1):
            stored_q_ids.append(q["id"])
            public_questions.append(
                {
                    "question_number": q_num,
                    "id": q["id"],
                    "topic": q["topic"],
                    "difficulty": q["difficulty"],
                    "prompt": q["prompt"],
                    "options": [
                        {"index": opt_i, "text": opt_text}
                        for opt_i, opt_text in enumerate(q["options"])
                    ],
                }
            )

        built_sections.append(
            {
                "section_index": sec_idx,
                "section_id": sec_cfg["section_id"],
                "title": sec_cfg["title"],
                "duration_seconds": duration_sec,
                "question_count": count,
                "questions": public_questions,
            }
        )
        answer_key_sections.append(
            {
                "section_index": sec_idx,
                "section_id": sec_cfg["section_id"],
                "title": sec_cfg["title"],
                "source_bank": src_bank,
                "source_key": src_key,
                "duration_seconds": duration_sec,
                "question_ids": stored_q_ids,
            }
        )

    assessment_id = f"moa_{uuid.uuid4().hex[:12]}"
    started_at = datetime.now(timezone.utc).isoformat()

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_mock_assessment_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO mock_assessment_attempts (
                id, student_id, pattern_id, company_name, status,
                allow_pause, allow_back_navigation, total_questions,
                results_json, started_at
            ) VALUES (?, ?, ?, ?, 'in_progress', ?, ?, ?, ?, ?)
            """,
            (
                assessment_id,
                sid,
                pattern["pattern_id"],
                pattern["company_name"],
                1 if pattern["allow_pause"] else 0,
                1 if pattern["allow_back_navigation"] else 0,
                total_questions,
                json.dumps({"blueprint_sections": answer_key_sections}),
                started_at,
            ),
        )
        conn.commit()
    finally:
        if close_after:
            conn.close()

    return {
        "assessment_id": assessment_id,
        "pattern_id": pattern["pattern_id"],
        "company_name": pattern["company_name"],
        "title": pattern["title"],
        "description": pattern["description"],
        "allow_pause": bool(pattern["allow_pause"]),
        "allow_back_navigation": bool(pattern["allow_back_navigation"]),
        "total_questions": total_questions,
        "total_duration_seconds": total_duration,
        "sections": built_sections,
        "started_at": started_at,
    }


def submit_mock_assessment(
    student_id: str,
    assessment_id: str,
    *,
    section_submissions: Dict[str, Any],
    aptitude_bank_path: str = DEFAULT_APTITUDE_BANK,
    skill_bank_path: str = DEFAULT_SKILL_QUIZ_BANK,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """
    Grade a completed or auto-submitted multi-section mock assessment and save the
    per-section scores and elapsed durations privately for `student_id`.
    `section_submissions` maps `section_id -> {"answers": {qid: selected_index}, "time_used_seconds": int, "closed_reason": str}`.
    """
    sid = str(student_id or "").strip()
    aid = str(assessment_id or "").strip()
    if not sid or not aid:
        raise ValueError("student_id and assessment_id are required.")

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_mock_assessment_table(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM mock_assessment_attempts WHERE id = ?", (aid,))
        row = cursor.fetchone()
        if not row:
            raise LookupError("Mock assessment attempt not found.")
        if str(row["student_id"]).strip() != sid:
            raise PermissionError("Only the owner can submit or view this mock assessment.")
        if row["status"] == "submitted":
            raise ValueError("This mock assessment has already been submitted.")

        meta_json = json.loads(row["results_json"] or "{}")
        blueprint_sections = meta_json.get("blueprint_sections") or []

        # Flatten both question banks by id for exact grading
        q_lookup: Dict[str, Dict[str, Any]] = {}
        for q_list in _load_aptitude_questions(aptitude_bank_path).values():
            for q in q_list:
                q_lookup[q["id"]] = q
        for q_list in _load_skill_quiz_questions(skill_bank_path).values():
            for q in q_list:
                q_lookup[q["id"]] = q

        sub_map = section_submissions if isinstance(section_submissions, dict) else {}
        section_summaries: List[Dict[str, Any]] = []
        detailed_sections: List[Dict[str, Any]] = []

        total_questions = 0
        total_correct = 0
        total_time_used = 0

        for sec in blueprint_sections:
            sec_id = sec["section_id"]
            sec_sub = sub_map.get(sec_id) or {}
            answers = sec_sub.get("answers") if isinstance(sec_sub.get("answers"), dict) else {}
            duration_limit = int(sec["duration_seconds"])
            try:
                time_used = max(0, min(duration_limit, int(sec_sub.get("time_used_seconds") or 0)))
            except (TypeError, ValueError):
                time_used = 0
            closed_reason = str(sec_sub.get("closed_reason") or "submitted").strip()

            sec_correct = 0
            sec_total = 0
            q_reviews: List[Dict[str, Any]] = []

            for qid in sec.get("question_ids", []):
                q_obj = q_lookup.get(qid)
                if not q_obj:
                    continue
                sec_total += 1
                raw_choice = answers.get(qid)
                try:
                    sel_idx = int(raw_choice) if raw_choice is not None and str(raw_choice).strip() != "" else None
                except (TypeError, ValueError):
                    sel_idx = None

                corr_idx = int(q_obj["correct_index"])
                is_corr = (sel_idx is not None) and (sel_idx == corr_idx)
                if is_corr:
                    sec_correct += 1

                opts = q_obj["options"]
                q_reviews.append(
                    {
                        "id": qid,
                        "topic": q_obj["topic"],
                        "prompt": q_obj["prompt"],
                        "selected_index": sel_idx,
                        "selected_text": opts[sel_idx] if sel_idx is not None and 0 <= sel_idx < len(opts) else "Unanswered",
                        "correct_index": corr_idx,
                        "correct_text": opts[corr_idx] if 0 <= corr_idx < len(opts) else "",
                        "is_correct": is_corr,
                        "explanation": q_obj.get("explanation", ""),
                    }
                )

            sec_acc = round((sec_correct / sec_total) * 100.0, 1) if sec_total > 0 else 0.0
            total_questions += sec_total
            total_correct += sec_correct
            total_time_used += time_used

            summary_item = {
                "section_id": sec_id,
                "title": sec["title"],
                "correct": sec_correct,
                "total": sec_total,
                "accuracy_pct": sec_acc,
                "time_used_seconds": time_used,
                "duration_seconds": duration_limit,
                "closed_reason": closed_reason,
            }
            section_summaries.append(summary_item)
            detailed_sections.append({**summary_item, "reviews": q_reviews})

        overall_pct = round((total_correct / total_questions) * 100.0, 1) if total_questions > 0 else 0.0
        submitted_at = datetime.now(timezone.utc).isoformat()
        full_results = {"sections": detailed_sections}

        cursor.execute(
            """
            UPDATE mock_assessment_attempts
            SET status = 'submitted',
                total_questions = ?,
                total_correct = ?,
                overall_score_pct = ?,
                total_time_used_seconds = ?,
                section_summary_json = ?,
                results_json = ?,
                submitted_at = ?
            WHERE id = ? AND student_id = ?
            """,
            (
                total_questions,
                total_correct,
                overall_pct,
                total_time_used,
                json.dumps(section_summaries),
                json.dumps(full_results),
                submitted_at,
                aid,
                sid,
            ),
        )
        conn.commit()

        return {
            "assessment_id": aid,
            "student_id": sid,
            "pattern_id": row["pattern_id"],
            "company_name": row["company_name"],
            "status": "submitted",
            "total_questions": total_questions,
            "total_correct": total_correct,
            "overall_score_pct": overall_pct,
            "total_time_used_seconds": total_time_used,
            "section_summary": section_summaries,
            "sections": detailed_sections,
            "submitted_at": submitted_at,
        }
    finally:
        if close_after:
            conn.close()


def list_user_mock_assessments(
    student_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """Return submitted mock assessment summaries strictly for `student_id`."""
    sid = str(student_id or "").strip()
    if not sid:
        return []

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_mock_assessment_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, pattern_id, company_name, status, total_questions, total_correct,
                   overall_score_pct, total_time_used_seconds, section_summary_json,
                   started_at, submitted_at
            FROM mock_assessment_attempts
            WHERE student_id = ? AND status = 'submitted'
            ORDER BY submitted_at DESC, rowid DESC
            """,
            (sid,),
        )
        items: List[Dict[str, Any]] = []
        for r in cursor.fetchall():
            items.append(
                {
                    "assessment_id": str(r[0]),
                    "pattern_id": str(r[1]),
                    "company_name": str(r[2]),
                    "status": str(r[3]),
                    "total_questions": int(r[4] or 0),
                    "total_correct": int(r[5] or 0),
                    "overall_score_pct": float(r[6] or 0.0),
                    "total_time_used_seconds": int(r[7] or 0),
                    "section_summary": json.loads(r[8] or "[]"),
                    "started_at": str(r[9] or ""),
                    "submitted_at": str(r[10] or ""),
                }
            )
        return items
    finally:
        if close_after:
            conn.close()


def get_mock_assessment_attempt(
    student_id: str,
    assessment_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Fetch one private submitted assessment result; raises PermissionError if owned by someone else."""
    sid = str(student_id or "").strip()
    aid = str(assessment_id or "").strip()
    if not sid or not aid:
        raise ValueError("student_id and assessment_id are required.")

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_mock_assessment_table(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM mock_assessment_attempts WHERE id = ?", (aid,))
        row = cursor.fetchone()
        if not row:
            raise LookupError("Mock assessment attempt not found.")
        if str(row["student_id"]).strip() != sid:
            raise PermissionError("Only the owner can view this mock assessment result.")

        return {
            "assessment_id": str(row["id"]),
            "student_id": str(row["student_id"]),
            "pattern_id": str(row["pattern_id"]),
            "company_name": str(row["company_name"]),
            "status": str(row["status"]),
            "allow_pause": bool(row["allow_pause"]),
            "allow_back_navigation": bool(row["allow_back_navigation"]),
            "total_questions": int(row["total_questions"] or 0),
            "total_correct": int(row["total_correct"] or 0),
            "overall_score_pct": float(row["overall_score_pct"] or 0.0),
            "total_time_used_seconds": int(row["total_time_used_seconds"] or 0),
            "section_summary": json.loads(row["section_summary_json"] or "[]"),
            "results": json.loads(row["results_json"] or "{}"),
            "started_at": str(row["started_at"] or ""),
            "submitted_at": str(row["submitted_at"] or ""),
        }
    finally:
        if close_after:
            conn.close()
