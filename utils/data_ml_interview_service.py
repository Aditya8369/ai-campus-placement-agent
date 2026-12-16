"""
Data Science, ML & Analytics Mock Interview Track Service (#1940).

Loads curated questions tagged by topic (statistics, probability, ML
fundamentals, model evaluation, analytics case) and difficulty tier, and
assembles mock interview sessions when the student selects the Data/ML track.
Existing general software tracks remain completely unchanged.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional


TRACK_GENERAL = "general"
TRACK_DATA_ML = "data_ml"

DATA_ML_QUESTIONS_PATH = Path(__file__).resolve().parents[1] / "data" / "data_ml_interview_questions.json"

TOPIC_ORDER = (
    "statistics",
    "probability",
    "ml_fundamentals",
    "model_evaluation",
    "analytics_case",
)

TOPIC_LABELS: Dict[str, str] = {
    "statistics": "Statistics",
    "probability": "Probability",
    "ml_fundamentals": "ML Fundamentals",
    "model_evaluation": "Model Evaluation",
    "analytics_case": "Analytics Case",
}

VALID_DIFFICULTIES = {"Beginner", "Intermediate", "Advanced"}


class DataMLTrackError(ValueError):
    """Raised when curated Data/ML question data is invalid."""


def normalize_interview_track(raw_track: Optional[str]) -> str:
    """Normalize track parameter; defaults safely to existing 'general' track."""
    val = (raw_track or "").strip().lower().replace("-", "_")
    if val in ("data_ml", "data", "ml", "data_science", "analytics", "ds"):
        return TRACK_DATA_ML
    return TRACK_GENERAL


def normalize_data_ml_topic(raw_topic: Optional[str]) -> str:
    """Normalize optional topic filter for the Data/ML track."""
    val = (raw_topic or "").strip().lower().replace("-", "_")
    return val if val in TOPIC_LABELS else ""


def load_data_ml_questions(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load and validate curated Data/ML interview questions from JSON."""
    target = Path(data_path) if data_path else DATA_ML_QUESTIONS_PATH
    if not target.exists():
        raise DataMLTrackError(f"Curated Data/ML question file not found: {target}")

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DataMLTrackError(f"Invalid JSON in {target}: {exc}") from exc

    questions = payload.get("questions") if isinstance(payload, dict) else None
    if not isinstance(questions, list) or not questions:
        raise DataMLTrackError("Curated file must define a non-empty 'questions' list.")

    seen_ids = set()
    for item in questions:
        if not isinstance(item, dict):
            raise DataMLTrackError("Each question entry must be a JSON object.")
        qid = str(item.get("id") or "").strip()
        if not qid or qid in seen_ids:
            raise DataMLTrackError(f"Missing or duplicate question id: {qid!r}")
        seen_ids.add(qid)
        for req in ("topic", "topic_label", "difficulty", "question"):
            if not str(item.get(req) or "").strip():
                raise DataMLTrackError(f"Question {qid!r} missing required field {req!r}")
        if item["topic"] not in TOPIC_LABELS:
            raise DataMLTrackError(f"Question {qid!r} has unknown topic {item['topic']!r}")
        if item["difficulty"] not in VALID_DIFFICULTIES:
            raise DataMLTrackError(f"Question {qid!r} has invalid difficulty {item['difficulty']!r}")

    return payload


def filter_data_ml_questions(
    *,
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    data_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Return curated Data/ML questions filtered by optional topic and difficulty."""
    payload = load_data_ml_questions(data_path=data_path)
    norm_topic = normalize_data_ml_topic(topic)
    norm_diff = (difficulty or "").strip().capitalize()
    if norm_diff not in VALID_DIFFICULTIES:
        norm_diff = ""

    return [
        dict(q)
        for q in payload["questions"]
        if (not norm_topic or q["topic"] == norm_topic)
        and (not norm_diff or q["difficulty"] == norm_diff)
    ]


def build_data_ml_session_questions(
    *,
    difficulty: str = "Intermediate",
    topic: Optional[str] = None,
    count: int = 10,
    data_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Build balanced topic+difficulty-tagged mock interview questions for the Data/ML track."""
    payload = load_data_ml_questions(data_path=data_path)
    all_questions = payload["questions"]
    norm_topic = normalize_data_ml_topic(topic)
    target_diff = difficulty if difficulty in VALID_DIFFICULTIES else "Intermediate"

    if norm_topic:
        pool = [q for q in all_questions if q["topic"] == norm_topic]
        preferred = [q for q in pool if q["difficulty"] == target_diff]
        remainder = [q for q in pool if q["difficulty"] != target_diff]
        ordered = (preferred + remainder)[: max(1, count)]
    else:
        # Round-robin across the 5 topics while prioritizing requested difficulty
        buckets: Dict[str, List[Dict[str, Any]]] = {}
        for t_key in TOPIC_ORDER:
            t_items = [q for q in all_questions if q["topic"] == t_key]
            preferred = [q for q in t_items if q["difficulty"] == target_diff]
            remainder = [q for q in t_items if q["difficulty"] != target_diff]
            buckets[t_key] = preferred + remainder

        ordered: List[Dict[str, Any]] = []
        cursor = 0
        target_count = max(1, min(int(count), len(all_questions)))
        while len(ordered) < target_count:
            added_any = False
            for t_key in TOPIC_ORDER:
                if cursor < len(buckets[t_key]):
                    ordered.append(buckets[t_key][cursor])
                    added_any = True
                    if len(ordered) >= target_count:
                        break
            if not added_any:
                break
            cursor += 1

    formatted: List[Dict[str, Any]] = []
    for idx, item in enumerate(ordered):
        formatted.append(
            {
                "index": idx,
                "id": item["id"],
                "type": item["topic_label"],
                "topic": item["topic"],
                "topic_label": item["topic_label"],
                "difficulty": item["difficulty"],
                "track": TRACK_DATA_ML,
                "question": item["question"],
                "key_points": list(item.get("key_points") or []),
                "is_behavioral": False,
            }
        )
    return formatted


def get_data_ml_track_summary(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return total question counts broken down by topic and difficulty."""
    payload = load_data_ml_questions(data_path=data_path)
    questions = payload["questions"]
    topic_counts = Counter(q["topic"] for q in questions)
    diff_counts = Counter(q["difficulty"] for q in questions)
    return {
        "track_id": TRACK_DATA_ML,
        "track_name": payload.get("track_name", "Data Science, ML & Analytics"),
        "total_questions": len(questions),
        "topics": [
            {
                "id": t_key,
                "label": TOPIC_LABELS[t_key],
                "count": topic_counts.get(t_key, 0),
            }
            for t_key in TOPIC_ORDER
        ],
        "difficulty_counts": {d: diff_counts.get(d, 0) for d in ("Beginner", "Intermediate", "Advanced")},
    }
