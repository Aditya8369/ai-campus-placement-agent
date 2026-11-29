"""
Interview Question Spaced-Repetition & Flashcard Service (#919)

Automatically creates flashcards for questions students scored low on in interview
sessions, schedules their reviews using the SuperMemo SM-2 spaced repetition algorithm,
and provides review tracking, card suspension/deletion, and privacy isolation.

SM-2 Algorithm Specifications:
- Quality rating q in [0, 5] (or mapped from string ratings 'again', 'hard', 'good', 'easy').
- Quality q >= 3 is a successful recall (pass):
    * If repetition == 0: interval = 1 day
    * If repetition == 1: interval = 6 days
    * If repetition >= 2: interval = round(previous_interval * ease_factor)
    * repetition incremented by 1
- Quality q < 3 is a failed recall:
    * repetition resets to 0
    * interval resets to 1 day
- Ease Factor (EF) update:
    * EF' = EF + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    * EF' = max(1.3, EF')
- Next review timestamp = review_timestamp + interval_days
- Suspended cards (status = 'suspended') are never included in due review queries.
- Duplicate questions for the same student are prevented via unique student_id + question_hash.
"""

import os
import re
import json
import sqlite3
import hashlib
import logging
import datetime
from typing import Dict, Any, List, Optional, Tuple, Union

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "instance", "placement_agent.db")

LOW_SCORE_THRESHOLD = 70.0  # Percentage out of 100 (or 7.0 out of 10)
DEFAULT_EASE_FACTOR = 2.5
MIN_EASE_FACTOR = 1.3

RATING_MAP = {
    "again": 1,
    "forgot": 1,
    "fail": 1,
    "blackout": 0,
    "hard": 3,
    "difficult": 3,
    "good": 4,
    "pass": 4,
    "easy": 5,
    "perfect": 5,
}


def _get_db_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    target_path = db_path or DB_PATH
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    conn = sqlite3.connect(target_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_flashcard_tables(db_path: Optional[str] = None):
    """Initializes the database schema for interview spaced-repetition flashcards."""
    conn = _get_db_connection(db_path)
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS interview_flashcards (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL,
                    question_hash TEXT NOT NULL,
                    question TEXT NOT NULL,
                    category TEXT DEFAULT 'Interview',
                    topic TEXT DEFAULT 'General',
                    difficulty TEXT DEFAULT 'Medium',
                    model_answer TEXT DEFAULT '',
                    key_points TEXT DEFAULT '[]',
                    source_score REAL,
                    repetition_number INTEGER DEFAULT 0,
                    ease_factor REAL DEFAULT 2.5,
                    interval_days INTEGER DEFAULT 1,
                    next_review_at TIMESTAMP NOT NULL,
                    last_reviewed_at TIMESTAMP,
                    status TEXT DEFAULT 'active', -- 'active', 'suspended', 'mastered'
                    review_count INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(student_id, question_hash)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_interview_fc_student_due
                ON interview_flashcards(student_id, next_review_at, status)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_interview_fc_student_status
                ON interview_flashcards(student_id, status)
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS interview_flashcard_reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    card_id INTEGER NOT NULL,
                    student_id TEXT NOT NULL,
                    rating INTEGER NOT NULL,
                    interval_days INTEGER NOT NULL,
                    ease_factor REAL NOT NULL,
                    reviewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(card_id) REFERENCES interview_flashcards(id) ON DELETE CASCADE
                )
            """)
    finally:
        conn.close()


init_flashcard_tables()


def hash_question(question: str) -> str:
    """Creates a normalized SHA-256 hash of the question text for deduplication."""
    cleaned = re.sub(r"\s+", " ", (question or "").strip().lower())
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def calculate_sm2(
    quality: int,
    repetition: int,
    interval: int,
    ease_factor: float
) -> Tuple[int, int, float]:
    """
    Computes (new_repetition, new_interval, new_ease_factor) according to the SM-2 algorithm.

    Args:
        quality: Integer quality rating [0, 5].
        repetition: Current repetition number (starts at 0).
        interval: Current interval in days (starts at 1).
        ease_factor: Current ease factor (starts at 2.5, min 1.3).

    Returns:
        Tuple of (new_repetition, new_interval, new_ease_factor)
    """
    q = max(0, min(5, int(quality)))

    # Calculate new ease factor
    # EF' = EF + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    new_ef = ease_factor + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    new_ef = max(MIN_EASE_FACTOR, round(new_ef, 3))

    if q >= 3:
        if repetition == 0:
            new_interval = 1
        elif repetition == 1:
            new_interval = 6
        else:
            new_interval = max(1, int(round(interval * new_ef)))
        new_repetition = repetition + 1
    else:
        new_repetition = 0
        new_interval = 1

    return new_repetition, new_interval, new_ef


def normalize_rating(rating: Union[int, float, str]) -> int:
    """Normalizes various rating representations (string or int) to integer 0..5."""
    if isinstance(rating, (int, float)):
        return max(0, min(5, int(round(rating))))

    clean_str = str(rating).strip().lower()
    if clean_str in RATING_MAP:
        return RATING_MAP[clean_str]

    try:
        val = int(clean_str)
        return max(0, min(5, val))
    except ValueError:
        return 3  # Default fallback to passing difficulty


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    """Converts a SQLite row to a Python dictionary, parsing JSON fields."""
    d = dict(row)
    if "key_points" in d and isinstance(d["key_points"], str):
        try:
            d["key_points"] = json.loads(d["key_points"])
        except Exception:
            d["key_points"] = [d["key_points"]] if d["key_points"] else []
    return d


class InterviewFlashcardService:
    """Service to create, schedule, review, and manage interview spaced repetition flashcards."""

    @classmethod
    def create_flashcard_from_low_score(
        cls,
        student_id: str,
        question: str,
        score: float,
        category: str = "Interview",
        topic: str = "General",
        difficulty: str = "Medium",
        model_answer: str = "",
        key_points: Optional[List[str]] = None,
        threshold: float = LOW_SCORE_THRESHOLD,
        db_path: Optional[str] = None,
        due_immediately: bool = True
    ) -> Dict[str, Any]:
        """
        Creates a flashcard if the student scored below the threshold on an interview question.
        Enforces deduplication: low-scored questions generate a card once, without duplicates.

        Returns:
            Dict containing:
            - 'created': bool
            - 'card': Dict of card data or None
            - 'reason': explanation string
        """
        if not student_id or not question or not question.strip():
            return {"created": False, "card": None, "reason": "invalid_parameters"}

        # Normalize score to 100-point scale if given on a 10-point scale
        normalized_score = float(score)
        if 0 < normalized_score <= 10.0:
            normalized_score *= 10.0

        if normalized_score >= threshold:
            return {
                "created": False,
                "card": None,
                "reason": f"score_{normalized_score:.1f}_above_threshold_{threshold:.1f}"
            }

        q_clean = question.strip()
        q_hash = hash_question(q_clean)
        now = datetime.datetime.now(datetime.timezone.utc)
        next_due = now if due_immediately else (now + datetime.timedelta(days=1))

        kp_json = json.dumps(key_points or [])

        conn = _get_db_connection(db_path)
        try:
            with conn:
                # Check if card already exists for this student and question
                existing = conn.execute(
                    "SELECT * FROM interview_flashcards WHERE student_id = ? AND question_hash = ?",
                    (student_id, q_hash)
                ).fetchone()

                if existing:
                    return {
                        "created": False,
                        "card": _row_to_dict(existing),
                        "reason": "already_exists"
                    }

                cursor = conn.execute("""
                    INSERT INTO interview_flashcards (
                        student_id, question_hash, question, category, topic, difficulty,
                        model_answer, key_points, source_score, repetition_number,
                        ease_factor, interval_days, next_review_at, status, review_count,
                        created_at, updated_at
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1, ?, 'active', 0,
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    )
                """, (
                    student_id, q_hash, q_clean, category, topic, difficulty,
                    model_answer, kp_json, normalized_score, DEFAULT_EASE_FACTOR,
                    next_due.isoformat()
                ))
                new_id = cursor.lastrowid

            return {
                "created": True,
                "card": cls.get_card_by_id(student_id, new_id, db_path=db_path),
                "reason": "card_created"
            }
        finally:
            conn.close()

    @classmethod
    def get_card_by_id(
        cls,
        student_id: str,
        card_id: int,
        db_path: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Retrieves a single card by ID, strictly respecting student privacy."""
        conn = _get_db_connection(db_path)
        try:
            row = conn.execute(
                "SELECT * FROM interview_flashcards WHERE id = ? AND student_id = ?",
                (card_id, student_id)
            ).fetchone()
            return _row_to_dict(row) if row else None
        finally:
            conn.close()

    @classmethod
    def get_due_cards(
        cls,
        student_id: str,
        as_of_date: Optional[datetime.datetime] = None,
        limit: int = 100,
        db_path: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieves cards that are currently due for review for the student.
        Suspended cards NEVER appear as due.
        Data is strictly private to student_id.
        """
        if not student_id:
            return []

        check_time = (as_of_date or datetime.datetime.now(datetime.timezone.utc)).isoformat()
        conn = _get_db_connection(db_path)
        try:
            rows = conn.execute("""
                SELECT * FROM interview_flashcards
                WHERE student_id = ?
                  AND status = 'active'
                  AND next_review_at <= ?
                ORDER BY next_review_at ASC
                LIMIT ?
            """, (student_id, check_time, limit)).fetchall()
            return [_row_to_dict(r) for r in rows]
        finally:
            conn.close()

    @classmethod
    def get_due_count(
        cls,
        student_id: str,
        as_of_date: Optional[datetime.datetime] = None,
        db_path: Optional[str] = None
    ) -> int:
        """Returns the number of due cards for the student. Suspended cards never count."""
        if not student_id:
            return 0

        check_time = (as_of_date or datetime.datetime.now(datetime.timezone.utc)).isoformat()
        conn = _get_db_connection(db_path)
        try:
            row = conn.execute("""
                SELECT COUNT(*) as count FROM interview_flashcards
                WHERE student_id = ?
                  AND status = 'active'
                  AND next_review_at <= ?
            """, (student_id, check_time)).fetchone()
            return int(row["count"]) if row else 0
        finally:
            conn.close()

    @classmethod
    def process_review(
        cls,
        student_id: str,
        card_id: int,
        rating: Union[int, float, str],
        reviewed_at: Optional[datetime.datetime] = None,
        db_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Processes a review for a card using the SM-2 algorithm.
        Updates repetition_number, interval_days, ease_factor, next_review_at.
        Enforces privacy: card must belong to student_id.
        """
        card = cls.get_card_by_id(student_id, card_id, db_path=db_path)
        if not card:
            raise ValueError(f"Flashcard #{card_id} not found or unauthorized.")

        quality = normalize_rating(rating)
        now = reviewed_at or datetime.datetime.now(datetime.timezone.utc)

        rep = card.get("repetition_number", 0)
        interval = card.get("interval_days", 1)
        ef = card.get("ease_factor", DEFAULT_EASE_FACTOR)

        new_rep, new_interval, new_ef = calculate_sm2(
            quality=quality,
            repetition=rep,
            interval=interval,
            ease_factor=ef
        )

        next_due = now + datetime.timedelta(days=new_interval)

        conn = _get_db_connection(db_path)
        try:
            with conn:
                conn.execute("""
                    UPDATE interview_flashcards
                    SET repetition_number = ?,
                        interval_days = ?,
                        ease_factor = ?,
                        last_reviewed_at = ?,
                        next_review_at = ?,
                        review_count = review_count + 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND student_id = ?
                """, (
                    new_rep, new_interval, new_ef,
                    now.isoformat(), next_due.isoformat(),
                    card_id, student_id
                ))

                conn.execute("""
                    INSERT INTO interview_flashcard_reviews (
                        card_id, student_id, rating, interval_days, ease_factor, reviewed_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    card_id, student_id, quality, new_interval, new_ef, now.isoformat()
                ))

            updated_card = cls.get_card_by_id(student_id, card_id, db_path=db_path)
            return {
                "success": True,
                "card": updated_card,
                "rating": quality,
                "interval_days": new_interval,
                "ease_factor": new_ef,
                "next_review_at": next_due.isoformat()
            }
        finally:
            conn.close()

    @classmethod
    def suspend_card(
        cls,
        student_id: str,
        card_id: int,
        db_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Suspends a flashcard so it never appears in due reviews."""
        card = cls.get_card_by_id(student_id, card_id, db_path=db_path)
        if not card:
            raise ValueError(f"Flashcard #{card_id} not found or unauthorized.")

        conn = _get_db_connection(db_path)
        try:
            with conn:
                conn.execute("""
                    UPDATE interview_flashcards
                    SET status = 'suspended', updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND student_id = ?
                """, (card_id, student_id))
            return {"success": True, "card_id": card_id, "status": "suspended"}
        finally:
            conn.close()

    @classmethod
    def unsuspend_card(
        cls,
        student_id: str,
        card_id: int,
        db_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Reactivates a suspended flashcard."""
        card = cls.get_card_by_id(student_id, card_id, db_path=db_path)
        if not card:
            raise ValueError(f"Flashcard #{card_id} not found or unauthorized.")

        conn = _get_db_connection(db_path)
        try:
            with conn:
                conn.execute("""
                    UPDATE interview_flashcards
                    SET status = 'active', updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND student_id = ?
                """, (card_id, student_id))
            return {"success": True, "card_id": card_id, "status": "active"}
        finally:
            conn.close()

    @classmethod
    def delete_card(
        cls,
        student_id: str,
        card_id: int,
        db_path: Optional[str] = None
    ) -> bool:
        """Deletes a flashcard permanently, ensuring student ownership."""
        conn = _get_db_connection(db_path)
        try:
            with conn:
                res = conn.execute(
                    "DELETE FROM interview_flashcards WHERE id = ? AND student_id = ?",
                    (card_id, student_id)
                )
                conn.execute(
                    "DELETE FROM interview_flashcard_reviews WHERE card_id = ?",
                    (card_id,)
                )
                return res.rowcount > 0
        finally:
            conn.close()

    @classmethod
    def list_student_cards(
        cls,
        student_id: str,
        status_filter: Optional[str] = None,
        category_filter: Optional[str] = None,
        limit: int = 100,
        db_path: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Lists cards owned by the student, optionally filtered by status and category."""
        if not student_id:
            return []

        query = "SELECT * FROM interview_flashcards WHERE student_id = ?"
        params: List[Any] = [student_id]

        if status_filter and status_filter.lower() != "all":
            query += " AND status = ?"
            params.append(status_filter.lower())

        if category_filter and category_filter.lower() != "all":
            query += " AND LOWER(category) = ?"
            params.append(category_filter.lower())

        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        conn = _get_db_connection(db_path)
        try:
            rows = conn.execute(query, tuple(params)).fetchall()
            return [_row_to_dict(r) for r in rows]
        finally:
            conn.close()

    @classmethod
    def get_flashcard_stats(
        cls,
        student_id: str,
        db_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Provides summary metrics on the student's flashcards deck."""
        if not student_id:
            return {
                "total_cards": 0,
                "due_today": 0,
                "active_cards": 0,
                "suspended_cards": 0,
                "mastered_cards": 0,
                "total_reviews": 0
            }

        due_count = cls.get_due_count(student_id, db_path=db_path)
        conn = _get_db_connection(db_path)
        try:
            counts = conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) as active,
                    SUM(CASE WHEN status = 'suspended' THEN 1 ELSE 0 END) as suspended,
                    SUM(CASE WHEN status = 'mastered' THEN 1 ELSE 0 END) as mastered,
                    SUM(review_count) as total_reviews
                FROM interview_flashcards
                WHERE student_id = ?
            """, (student_id,)).fetchone()

            return {
                "total_cards": int(counts["total"] or 0),
                "due_today": due_count,
                "active_cards": int(counts["active"] or 0),
                "suspended_cards": int(counts["suspended"] or 0),
                "mastered_cards": int(counts["mastered"] or 0),
                "total_reviews": int(counts["total_reviews"] or 0),
            }
        finally:
            conn.close()


def record_interview_flashcard_if_low_score(
    student_id: str,
    question: str,
    score: float,
    category: str = "Interview",
    topic: str = "General",
    difficulty: str = "Medium",
    model_answer: str = "",
    key_points: Optional[List[str]] = None,
    threshold: float = LOW_SCORE_THRESHOLD,
    db_path: Optional[str] = None,
    due_immediately: bool = True
) -> Dict[str, Any]:
    """Helper shortcut for recording flashcard from an evaluation result."""
    return InterviewFlashcardService.create_flashcard_from_low_score(
        student_id=student_id,
        question=question,
        score=score,
        category=category,
        topic=topic,
        difficulty=difficulty,
        model_answer=model_answer,
        key_points=key_points,
        threshold=threshold,
        db_path=db_path,
        due_immediately=due_immediately
    )
