"""
HR Question Answer Bank Service (#920)
======================================
Enables students to write, edit, refine, and save polished answers to 20 common HR
interview questions. Provides:
1. Strict per-user ownership and privacy (only the owner can view, edit, review, or delete their answers).
2. Live word count and estimated speaking time calculation (default 130-150 words per minute speaking rate).
3. Optional AI review of a single answer (evaluating clarity, length, and red flags) that
   strictly provides feedback and NEVER rewrites the student's answer without their explicit request.
   AI model calls use google-genai / utils.gemini and can be mocked in tests.
4. Export bank data for printable formatted page view.
"""

from __future__ import annotations

import json
import logging
import math
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from utils.database import get_db_connection

logger = logging.getLogger(__name__)

# Standard speaking rate: 130 words per minute (industry standard for clear, articulate speech)
WORDS_PER_MINUTE: int = 130

# 20 Common HR Interview Questions Curated for Placement Preparation
DEFAULT_HR_QUESTIONS: List[Dict[str, Any]] = [
    {
        "id": "hr_q_01",
        "question": "Tell me about yourself.",
        "category": "Introduction",
        "key_takeaway": "Structure into Present (education/role), Past (key projects/achievements), and Future (why this role). Keep to 1-2 minutes.",
    },
    {
        "id": "hr_q_02",
        "question": "What are your greatest strengths?",
        "category": "Self-Assessment",
        "key_takeaway": "Pick 2-3 genuine engineering/problem-solving strengths backed with concrete project or teamwork examples.",
    },
    {
        "id": "hr_q_03",
        "question": "What is your greatest weakness and how are you working to improve it?",
        "category": "Self-Assessment",
        "key_takeaway": "Name a real, non-fatal area (e.g., public speaking, over-engineering early) and highlight actionable steps taken.",
    },
    {
        "id": "hr_q_04",
        "question": "Why do you want to join our company?",
        "category": "Motivation",
        "key_takeaway": "Demonstrate knowledge of company products, culture, or engineering tech stack beyond surface marketing pages.",
    },
    {
        "id": "hr_q_05",
        "question": "Where do you see yourself in 3 to 5 years?",
        "category": "Career Goals",
        "key_takeaway": "Show ambition paired with commitment: deepening technical mastery, owning services, and mentoring peers.",
    },
    {
        "id": "hr_q_06",
        "question": "Why should we hire you over other qualified candidates?",
        "category": "Value Proposition",
        "key_takeaway": "Connect your unique intersection of technical competencies, fast adaptability, and demonstrated project outcomes.",
    },
    {
        "id": "hr_q_07",
        "question": "Describe a challenging situation or conflict in a team project and how you handled it.",
        "category": "Behavioral & Teamwork",
        "key_takeaway": "Use STAR format: focus on active communication, objective problem-solving, and positive resolution.",
    },
    {
        "id": "hr_q_08",
        "question": "How do you handle tight deadlines or stressful pressure?",
        "category": "Work Ethic",
        "key_takeaway": "Explain your prioritization system (e.g. Eisenhower matrix, breaking tasks, clear stakeholder updates).",
    },
    {
        "id": "hr_q_09",
        "question": "Tell me about a time you made a mistake or failed. What did you learn?",
        "category": "Accountability & Growth",
        "key_takeaway": "Own the mistake honestly, focus on immediate mitigation, and outline guardrails put in place since.",
    },
    {
        "id": "hr_q_10",
        "question": "How do you handle critical feedback or code review pushback?",
        "category": "Adaptability",
        "key_takeaway": "Separate ego from work, appreciate diverse engineering perspectives, and adopt suggestions objectively.",
    },
    {
        "id": "hr_q_11",
        "question": "What are your salary expectations for this role?",
        "category": "Compensation",
        "key_takeaway": "Cite industry standards for entry-level engineering cohorts, or focus on total growth opportunity first.",
    },
    {
        "id": "hr_q_12",
        "question": "Are you comfortable working in different shifts or relocating if required?",
        "category": "Flexibility",
        "key_takeaway": "Express genuine enthusiasm for location flexibility, hybrid policies, and collaborative team schedules.",
    },
    {
        "id": "hr_q_13",
        "question": "What motivates you to perform your best work every day?",
        "category": "Motivation",
        "key_takeaway": "Discuss intrinsic drivers: building reliable systems, solving difficult user problems, and continuous learning.",
    },
    {
        "id": "hr_q_14",
        "question": "Describe your ideal work environment and team culture.",
        "category": "Culture Fit",
        "key_takeaway": "Emphasize collaboration, psychological safety, transparent feedback, and opportunities for autonomy.",
    },
    {
        "id": "hr_q_15",
        "question": "How do you stay updated with emerging technologies and engineering practices?",
        "category": "Continuous Learning",
        "key_takeaway": "Mention specific engineering blogs, open-source repos, books, technical newsletters, or hobby projects.",
    },
    {
        "id": "hr_q_16",
        "question": "Tell me about a time you had to learn a completely new technology or tool quickly.",
        "category": "Adaptability",
        "key_takeaway": "Walk through your fast-learning methodology: documentation, toy prototypes, debugging, and production delivery.",
    },
    {
        "id": "hr_q_17",
        "question": "How do you prioritize multiple conflicting tasks or assignments?",
        "category": "Time Management",
        "key_takeaway": "Explain urgency vs. importance criteria, proactive communication with mentors/leads, and deliverable tracking.",
    },
    {
        "id": "hr_q_18",
        "question": "Have you ever disagreed with a team lead or professor's decision? What happened?",
        "category": "Professionalism",
        "key_takeaway": "Highlight respectful data-backed discussion, followed by full commitment once a final consensus is reached.",
    },
    {
        "id": "hr_q_19",
        "question": "What is one achievement or project you are most proud of so far?",
        "category": "Accomplishments",
        "key_takeaway": "Highlight measurable impact (e.g. latency reduced by 40%, 500 active users, completed ahead of schedule).",
    },
    {
        "id": "hr_q_20",
        "question": "Do you have any questions for us?",
        "category": "Closing & Curiosity",
        "key_takeaway": "Never say 'no'. Ask thoughtful questions about engineering challenges, team onboarding, or company roadmap.",
    },
]

# Quick question index lookup
_QUESTIONS_MAP: Dict[str, Dict[str, Any]] = {q["id"]: q for q in DEFAULT_HR_QUESTIONS}


def count_words(text: str) -> int:
    """Computes exact word count using regex word boundary matching."""
    if not text or not text.strip():
        return 0
    words = re.findall(r"\b\w+(?:['’-]\w+)?\b", text.strip())
    return len(words)


def calculate_speaking_time(
    word_count: int, words_per_minute: int = WORDS_PER_MINUTE
) -> Dict[str, Any]:
    """
    Calculates estimated speaking time for a given word count.
    Returns:
    - total_seconds: integer seconds
    - minutes: integer minutes
    - seconds: remaining integer seconds
    - formatted: human readable string (e.g., '1m 30s' or '45s')
    """
    if word_count <= 0:
        return {
            "total_seconds": 0,
            "minutes": 0,
            "seconds": 0,
            "formatted": "0s",
        }

    total_seconds = int(math.ceil((word_count / words_per_minute) * 60))
    minutes = total_seconds // 60
    seconds = total_seconds % 60

    if minutes > 0:
        formatted = f"{minutes}m {seconds}s" if seconds > 0 else f"{minutes}m"
    else:
        formatted = f"{seconds}s"

    return {
        "total_seconds": total_seconds,
        "minutes": minutes,
        "seconds": seconds,
        "formatted": formatted,
    }


def init_hr_answer_bank_tables() -> None:
    """Initializes the database table and indices for HR answer bank answers."""
    conn = get_db_connection()
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS student_hr_answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    answer_id TEXT UNIQUE NOT NULL,
                    student_id TEXT NOT NULL,
                    question_id TEXT NOT NULL,
                    question_text TEXT NOT NULL,
                    answer_text TEXT NOT NULL DEFAULT '',
                    word_count INTEGER DEFAULT 0,
                    speaking_time_seconds INTEGER DEFAULT 0,
                    ai_review_json TEXT DEFAULT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(student_id, question_id)
                )
                """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_hr_answers_student
                ON student_hr_answers(student_id)
                """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_hr_answers_student_question
                ON student_hr_answers(student_id, question_id)
                """)
    finally:
        conn.close()


# Ensure tables are created on module load
init_hr_answer_bank_tables()


class HRAnswerBankService:
    """Service handling CRUD, metrics calculation, and optional AI review for HR answers."""

    @staticmethod
    def get_questions() -> List[Dict[str, Any]]:
        """Returns the list of 20 common HR questions."""
        return [dict(q) for q in DEFAULT_HR_QUESTIONS]

    @staticmethod
    def get_question_by_id(question_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single question specification by id."""
        q = _QUESTIONS_MAP.get(question_id)
        return dict(q) if q else None

    @classmethod
    def save_answer(
        cls,
        student_id: str,
        question_id: str,
        answer_text: str,
    ) -> Dict[str, Any]:
        """
        Saves or updates a student's answer for a specific HR question.
        Ensures strict student ownership and updates live word count & speaking time.
        """
        cleaned_student_id = (student_id or "default_student").strip()
        question_info = cls.get_question_by_id(question_id)
        if not question_info:
            raise ValueError(f"Invalid question ID '{question_id}'.")

        cleaned_text = (answer_text or "").strip()
        words = count_words(cleaned_text)
        sp_time = calculate_speaking_time(words)
        total_seconds = sp_time["total_seconds"]
        now_iso = datetime.now(timezone.utc).isoformat()

        conn = get_db_connection()
        try:
            with conn:
                existing = conn.execute(
                    "SELECT answer_id, ai_review_json FROM student_hr_answers WHERE student_id = ? AND question_id = ?",
                    (cleaned_student_id, question_id),
                ).fetchone()

                if existing:
                    answer_id = existing["answer_id"]
                    conn.execute(
                        """
                        UPDATE student_hr_answers
                        SET answer_text = ?,
                            word_count = ?,
                            speaking_time_seconds = ?,
                            updated_at = ?
                        WHERE student_id = ? AND question_id = ?
                        """,
                        (
                            cleaned_text,
                            words,
                            total_seconds,
                            now_iso,
                            cleaned_student_id,
                            question_id,
                        ),
                    )
                else:
                    answer_id = f"hr_ans_{uuid.uuid4().hex[:12]}"
                    conn.execute(
                        """
                        INSERT INTO student_hr_answers (
                            answer_id,
                            student_id,
                            question_id,
                            question_text,
                            answer_text,
                            word_count,
                            speaking_time_seconds,
                            created_at,
                            updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            answer_id,
                            cleaned_student_id,
                            question_id,
                            question_info["question"],
                            cleaned_text,
                            words,
                            total_seconds,
                            now_iso,
                            now_iso,
                        ),
                    )

            return cls.get_answer(cleaned_student_id, question_id)
        finally:
            conn.close()

    @classmethod
    def get_answer(
        cls,
        student_id: str,
        question_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieves a single question answer for the owning student.
        Guarantees only the owner can read their answer.
        """
        cleaned_student_id = (student_id or "default_student").strip()
        conn = get_db_connection()
        try:
            row = conn.execute(
                """
                SELECT * FROM student_hr_answers
                WHERE student_id = ? AND question_id = ?
                """,
                (cleaned_student_id, question_id),
            ).fetchone()
            if not row:
                return None
            return cls._format_row(row)
        finally:
            conn.close()

    @classmethod
    def list_answers(
        cls,
        student_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Lists all answers saved by the student merged with all 20 questions.
        Strict isolation: only returns the requested student's answers.
        """
        cleaned_student_id = (student_id or "default_student").strip()
        conn = get_db_connection()
        try:
            rows = conn.execute(
                """
                SELECT * FROM student_hr_answers
                WHERE student_id = ?
                ORDER BY id ASC
                """,
                (cleaned_student_id,),
            ).fetchall()

            saved_map = {row["question_id"]: cls._format_row(row) for row in rows}

            merged: List[Dict[str, Any]] = []
            for q in DEFAULT_HR_QUESTIONS:
                qid = q["id"]
                if qid in saved_map:
                    item = dict(saved_map[qid])
                    item["category"] = q["category"]
                    item["key_takeaway"] = q["key_takeaway"]
                    merged.append(item)
                else:
                    merged.append(
                        {
                            "answer_id": None,
                            "student_id": cleaned_student_id,
                            "question_id": qid,
                            "question_text": q["question"],
                            "category": q["category"],
                            "key_takeaway": q["key_takeaway"],
                            "answer_text": "",
                            "word_count": 0,
                            "speaking_time_seconds": 0,
                            "speaking_time_formatted": "0s",
                            "ai_review": None,
                            "created_at": None,
                            "updated_at": None,
                            "has_answer": False,
                        }
                    )

            return merged
        finally:
            conn.close()

    @classmethod
    def get_bank_summary(cls, student_id: str) -> Dict[str, Any]:
        """Calculates bank progress stats (total answered, total words, total speaking time)."""
        answers = cls.list_answers(student_id)
        total_questions = len(DEFAULT_HR_QUESTIONS)
        answered_count = sum(1 for a in answers if a.get("has_answer"))
        total_words = sum(a.get("word_count", 0) for a in answers)
        total_seconds = sum(a.get("speaking_time_seconds", 0) for a in answers)
        sp_time = calculate_speaking_time(total_words)

        reviewed_count = sum(1 for a in answers if a.get("ai_review") is not None)

        return {
            "total_questions": total_questions,
            "answered_count": answered_count,
            "progress_percentage": (
                round((answered_count / total_questions) * 100) if total_questions else 0
            ),
            "total_words": total_words,
            "total_speaking_seconds": total_seconds,
            "total_speaking_formatted": sp_time["formatted"],
            "reviewed_count": reviewed_count,
        }

    @classmethod
    def review_answer_with_ai(
        cls,
        student_id: str,
        question_id: str,
        custom_instructions: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Offers an optional AI review of a single answer (clarity, length, red flags).
        CRITICAL REQUIREMENT:
        - Never rewrites the whole answer without the student's request.
        - Provides constructive suggestions, length assessment, clarity score, and detected red flags.
        - Uses mocked model in tests via utils.gemini.get_gemini_client.
        """
        cleaned_student_id = (student_id or "default_student").strip()
        answer_record = cls.get_answer(cleaned_student_id, question_id)
        if not answer_record or not answer_record.get("answer_text"):
            raise ValueError(
                "Cannot review an empty answer. Please write and save an answer first."
            )

        question_info = cls.get_question_by_id(question_id)
        question_text = (
            question_info["question"] if question_info else answer_record.get("question_text", "")
        )
        answer_text = answer_record["answer_text"]
        word_count = answer_record["word_count"]
        speaking_time = answer_record["speaking_time_formatted"]

        # Call AI review using utils.gemini / google-genai
        review_data = cls._generate_ai_review(
            question=question_text,
            answer=answer_text,
            word_count=word_count,
            speaking_time=speaking_time,
            custom_instructions=custom_instructions,
        )

        # Persist the review into the database for this answer
        now_iso = datetime.now(timezone.utc).isoformat()
        review_data["reviewed_at"] = now_iso

        conn = get_db_connection()
        try:
            with conn:
                conn.execute(
                    """
                    UPDATE student_hr_answers
                    SET ai_review_json = ?,
                        updated_at = ?
                    WHERE student_id = ? AND question_id = ?
                    """,
                    (
                        json.dumps(review_data, ensure_ascii=False),
                        now_iso,
                        cleaned_student_id,
                        question_id,
                    ),
                )
        finally:
            conn.close()

        updated_answer = cls.get_answer(cleaned_student_id, question_id)
        return {
            "status": "success",
            "review": review_data,
            "answer": updated_answer,
        }

    @classmethod
    def clear_review(
        cls,
        student_id: str,
        question_id: str,
    ) -> bool:
        """Clears AI review from a student's answer."""
        cleaned_student_id = (student_id or "default_student").strip()
        conn = get_db_connection()
        try:
            with conn:
                cur = conn.execute(
                    """
                    UPDATE student_hr_answers
                    SET ai_review_json = NULL,
                        updated_at = ?
                    WHERE student_id = ? AND question_id = ?
                    """,
                    (datetime.now(timezone.utc).isoformat(), cleaned_student_id, question_id),
                )
                return cur.rowcount > 0
        finally:
            conn.close()

    @classmethod
    def delete_answer(
        cls,
        student_id: str,
        question_id: str,
    ) -> bool:
        """Deletes a student's answer for a question. Guarantees only the owner can delete."""
        cleaned_student_id = (student_id or "default_student").strip()
        conn = get_db_connection()
        try:
            with conn:
                cur = conn.execute(
                    """
                    DELETE FROM student_hr_answers
                    WHERE student_id = ? AND question_id = ?
                    """,
                    (cleaned_student_id, question_id),
                )
                return cur.rowcount > 0
        finally:
            conn.close()

    @classmethod
    def _generate_ai_review(
        cls,
        question: str,
        answer: str,
        word_count: int,
        speaking_time: str,
        custom_instructions: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Internal helper to generate AI review using utils.gemini.get_gemini_client.
        Evaluates:
        - clarity: feedback on articulate structure, flow, and delivery tone.
        - length: feedback on word count (recommended ~100-250 words / ~1-2 mins speaking time).
        - red flags: identifies dangerous interview cliches, lack of examples, arrogance, or negative remarks.
        - suggestions: list of actionable improvement bullet points.
        - clarity_score: integer score out of 100.
        Note: NEVER rewrites the full answer unless explicitly instructed.
        """
        from utils.gemini import get_gemini_client
        import config

        system_instruction = (
            "You are an expert HR Interview Coach and Campus Placement Evaluator. "
            "Analyze the student's prepared answer to the HR interview question. "
            "CRITICAL RULE: Do NOT rewrite the student's whole answer. Your job is strictly to "
            "provide review feedback covering clarity, length assessment, red flags, and concise actionable suggestions. "
            "Respond ONLY with a valid JSON object matching the exact schema specified."
        )

        prompt_payload = {
            "question": question,
            "student_answer": answer,
            "word_count": word_count,
            "estimated_speaking_time": speaking_time,
            "review_guidelines": {
                "clarity": "Assess structure, tone, conciseness, and articulation.",
                "length": "Evaluate whether length is appropriate (typical ideal is 100-250 words / 45-120 seconds).",
                "red_flags": "Identify negative language, clichés (e.g. 'I work too hard'), arrogance, or missing examples.",
                "do_not_rewrite": "Never produce a full replacement answer.",
            },
        }
        if custom_instructions:
            prompt_payload["additional_student_note"] = custom_instructions

        full_prompt = (
            f"{system_instruction}\n\n"
            f"Candidate Submission:\n{json.dumps(prompt_payload, indent=2)}\n\n"
            "Return JSON matching:\n"
            "{\n"
            '  "clarity_score": <int 0-100>,\n'
            '  "clarity_feedback": "<brief analysis of clarity and tone>",\n'
            '  "length_assessment": "<assessment of word count and pacing (e.g. Optimal, Too Brief, Too Verbose)>",\n'
            '  "length_feedback": "<actionable pacing recommendation>",\n'
            '  "red_flags_detected": ["<list of any red flags, clichés, or warnings, or empty list if none>"],\n'
            '  "strengths": ["<1-3 key positive aspects of the answer>"],\n'
            '  "suggestions": ["<2-4 actionable bullet points to improve without rewriting>"]\n'
            "}"
        )

        try:
            client = get_gemini_client()
            cfg = {
                "temperature": 0.2,
                "response_mime_type": "application/json",
            }
            model_name = getattr(config, "GEMINI_MODEL", "gemini-2.5-flash")
            response = client.models.generate_content(
                model=model_name,
                contents=full_prompt,
                config=cfg,
            )

            raw_text = getattr(response, "text", "") or ""
            parsed = cls._parse_review_json(raw_text)
            return parsed
        except Exception as e:
            logger.warning(
                f"AI review generation failed or returned error: {e}. Generating rule-based fallback review."
            )
            return cls._fallback_rule_based_review(question, answer, word_count)

    @staticmethod
    def _parse_review_json(raw_text: str) -> Dict[str, Any]:
        """Safely parses JSON string or extracts json substring from model response."""
        if not raw_text or not raw_text.strip():
            raise ValueError("Empty response text from AI model")

        cleaned = raw_text.strip()
        if "```json" in cleaned:
            cleaned = cleaned.split("```json", 1)[1].split("```", 1)[0].strip()
        elif "```" in cleaned:
            cleaned = cleaned.split("```", 1)[1].split("```", 1)[0].strip()

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            # Try to match the outermost JSON curly braces
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if match:
                data = json.loads(match.group(0))
            else:
                raise ValueError("Could not extract valid JSON from model response")

        # Normalize fields
        score = data.get("clarity_score")
        try:
            score = int(score)
            score = max(0, min(100, score))
        except (ValueError, TypeError):
            score = 75

        return {
            "clarity_score": score,
            "clarity_feedback": str(
                data.get("clarity_feedback") or "Clear and structured answer."
            ).strip(),
            "length_assessment": str(data.get("length_assessment") or "Optimal").strip(),
            "length_feedback": str(
                data.get("length_feedback") or "Good speaking length for an HR interview."
            ).strip(),
            "red_flags_detected": [str(rf) for rf in data.get("red_flags_detected", []) if rf],
            "strengths": [str(s) for s in data.get("strengths", []) if s],
            "suggestions": [str(s) for s in data.get("suggestions", []) if s],
        }

    @staticmethod
    def _fallback_rule_based_review(question: str, answer: str, word_count: int) -> Dict[str, Any]:
        """High-quality rule-based fallback when AI client is unavailable or in offline mode."""
        lower_ans = answer.lower()
        red_flags: List[str] = []
        strengths: List[str] = []
        suggestions: List[str] = []

        # Length evaluation
        if word_count < 40:
            length_assessment = "Too Brief"
            length_feedback = "Answer is quite short (<40 words). Expand with a concrete situation, example, or project context."
            suggestions.append(
                "Add a concrete engineering project or academic example to substantiate your points."
            )
            score = 60
        elif word_count > 300:
            length_assessment = "Too Verbose"
            length_feedback = "Answer exceeds 300 words (>2.5 mins). In a real interview, aim to keep it concise and under 2 minutes."
            suggestions.append(
                "Trim filler details and focus directly on your key contribution and takeaway."
            )
            score = 68
        else:
            length_assessment = "Optimal"
            length_feedback = f"Good speaking length ({word_count} words, approx 1-2 minutes). Ideal for keeping the interviewer engaged."
            strengths.append("Well-proportioned response length that fits interview time limits.")
            score = 82

        # Check for common clichés / red flags
        cliches = [
            (
                "perfectionist",
                "Claiming 'perfectionism' as a weakness is an overused cliché. Choose a real skill you are developing instead.",
            ),
            (
                "workaholic",
                "Saying 'I work too hard' sounds insincere. Frame authentic areas of improvement.",
            ),
            (
                "no weaknesses",
                "Stating you have no weaknesses demonstrates a lack of self-awareness.",
            ),
            ("hate", "Avoid negative remarks about previous professors, peers, or managers."),
            (
                "money",
                "Focus primarily on technological challenges and team culture rather than immediate financial gain.",
            ),
        ]
        for trigger, warning in cliches:
            if trigger in lower_ans:
                red_flags.append(warning)
                score = max(40, score - 10)

        # Look for concrete positive patterns
        if any(
            term in lower_ans
            for term in ["project", "team", "learned", "result", "improved", "technolog"]
        ):
            strengths.append("Mentions specific learning, teamwork, or practical experience.")
        else:
            suggestions.append("Mention a concrete experience or project to anchor your claims.")

        if not suggestions:
            suggestions.append(
                "Practice rehearsing this response out loud to ensure a natural, conversational delivery."
            )

        return {
            "clarity_score": score,
            "clarity_feedback": "The answer is straightforward and covers the premise of the question.",
            "length_assessment": length_assessment,
            "length_feedback": length_feedback,
            "red_flags_detected": red_flags,
            "strengths": strengths or ["Direct address to the interview question."],
            "suggestions": suggestions,
        }

    @staticmethod
    def _format_row(row: sqlite3.Row) -> Dict[str, Any]:
        """Formats a database row into a structured dictionary."""
        record = dict(row)
        words = record.get("word_count", 0)
        sp_time = calculate_speaking_time(words)
        ai_review_raw = record.get("ai_review_json")
        ai_review = None
        if ai_review_raw:
            try:
                ai_review = (
                    json.loads(ai_review_raw) if isinstance(ai_review_raw, str) else ai_review_raw
                )
            except Exception:
                ai_review = None

        q_info = _QUESTIONS_MAP.get(record.get("question_id", ""))

        return {
            "answer_id": record.get("answer_id"),
            "student_id": record.get("student_id"),
            "question_id": record.get("question_id"),
            "question_text": record.get("question_text"),
            "category": q_info.get("category", "General") if q_info else "General",
            "key_takeaway": q_info.get("key_takeaway", "") if q_info else "",
            "answer_text": record.get("answer_text", "") or "",
            "word_count": words,
            "speaking_time_seconds": record.get("speaking_time_seconds", sp_time["total_seconds"]),
            "speaking_time_formatted": sp_time["formatted"],
            "ai_review": ai_review,
            "created_at": record.get("created_at"),
            "updated_at": record.get("updated_at"),
            "has_answer": bool((record.get("answer_text") or "").strip()),
        }


# Global singleton instance
hr_answer_bank_service = HRAnswerBankService()
