"""
Cloud Fundamentals Practice Service (#2375)
==========================================
Loads curated cloud fundamentals questions (cloud models, virtual machines,
containers, serverless, storage, networking) from data/cloud_fundamentals_questions.json,
scores quick quizzes deterministically without AI calls, and provides short
explanations + one official resource link per question for quiz & spoken-answer modes.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "cloud_fundamentals_questions.json"
VALID_DIFFICULTIES = ("easy", "medium", "hard")


def load_cloud_fundamentals_bank(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load the curated cloud fundamentals question bank JSON."""
    path = Path(data_path) if data_path else _DATA_PATH
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    return {
        "schema_version": str(payload.get("schema_version", "1.0")),
        "last_reviewed": str(payload.get("last_reviewed", "")),
        "topics": list(payload.get("topics", [])),
        "questions": list(payload.get("questions", [])),
    }


def get_cloud_fundamentals_catalog(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return cloud topic metadata, difficulty tags, and question counts."""
    bank = load_cloud_fundamentals_bank(data_path)
    questions = bank["questions"]

    topic_counts: Dict[str, int] = {}
    difficulty_counts: Dict[str, int] = {d: 0 for d in VALID_DIFFICULTIES}
    for q in questions:
        t = str(q.get("topic", ""))
        d = str(q.get("difficulty", "")).lower()
        topic_counts[t] = topic_counts.get(t, 0) + 1
        if d in difficulty_counts:
            difficulty_counts[d] += 1

    enriched_topics = []
    for t in bank["topics"]:
        key = str(t.get("key", ""))
        enriched_topics.append({**t, "question_count": topic_counts.get(key, 0)})

    return {
        "topics": enriched_topics,
        "difficulties": list(VALID_DIFFICULTIES),
        "total_questions": len(questions),
        "topic_counts": topic_counts,
        "difficulty_counts": difficulty_counts,
    }


def filter_cloud_fundamentals_questions(
    topic: Optional[str] = None,
    difficulty: Optional[str] = None,
    *,
    include_answers: bool = True,
    data_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Filter cloud fundamentals questions by sub-topic and/or difficulty."""
    bank = load_cloud_fundamentals_bank(data_path)
    valid_topics = {str(t.get("key", "")) for t in bank["topics"]}

    clean_topic = (topic or "").strip().lower()
    clean_diff = (difficulty or "").strip().lower()

    if clean_topic and clean_topic != "all" and clean_topic not in valid_topics:
        raise ValueError(
            f"Unsupported cloud topic '{topic}'. Choose from: {', '.join(sorted(valid_topics))}."
        )
    if clean_diff and clean_diff != "all" and clean_diff not in VALID_DIFFICULTIES:
        raise ValueError(
            f"Invalid difficulty '{difficulty}'. Choose from: {', '.join(VALID_DIFFICULTIES)}."
        )

    results: List[Dict[str, Any]] = []
    for q in bank["questions"]:
        q_topic = str(q.get("topic", "")).lower()
        q_diff = str(q.get("difficulty", "")).lower()
        if clean_topic and clean_topic != "all" and q_topic != clean_topic:
            continue
        if clean_diff and clean_diff != "all" and q_diff != clean_diff:
            continue

        item = {
            "id": q["id"],
            "topic": q["topic"],
            "difficulty": q["difficulty"],
            "question": q["question"],
            "choices": list(q.get("choices", [])),
            "resource_title": q["resource_title"],
            "resource_url": q["resource_url"],
            "key_concepts": list(q.get("key_concepts", [])),
        }
        if include_answers:
            item["correct_index"] = int(q["correct_index"])
            item["explanation"] = q["explanation"]
        results.append(item)

    return results


def score_cloud_fundamentals_quiz(
    answers: List[Dict[str, Any]],
    *,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Deterministically score multiple-choice cloud quiz answers without an AI call."""
    if not isinstance(answers, list) or not answers:
        raise ValueError("Provide at least one quiz answer to score.")

    bank = load_cloud_fundamentals_bank(data_path)
    by_id = {q["id"]: q for q in bank["questions"] if q.get("id")}

    results: List[Dict[str, Any]] = []
    correct_count = 0
    seen_ids = set()

    for entry in answers:
        if not isinstance(entry, dict):
            continue
        qid = str(entry.get("question_id") or "").strip()
        if not qid or qid in seen_ids or qid not in by_id:
            continue
        seen_ids.add(qid)
        q = by_id[qid]
        raw_choice = entry.get("selected_index")
        try:
            selected_idx = int(raw_choice) if raw_choice is not None else -1
        except (TypeError, ValueError):
            selected_idx = -1

        expected_idx = int(q["correct_index"])
        is_correct = selected_idx == expected_idx
        if is_correct:
            correct_count += 1

        choices = list(q.get("choices", []))
        correct_text = choices[expected_idx] if 0 <= expected_idx < len(choices) else ""
        results.append(
            {
                "question_id": qid,
                "topic": q["topic"],
                "difficulty": q["difficulty"],
                "selected_index": selected_idx,
                "correct_index": expected_idx,
                "correct_option": correct_text,
                "is_correct": is_correct,
                "explanation": q["explanation"],
                "resource_title": q["resource_title"],
                "resource_url": q["resource_url"],
            }
        )

    if not results:
        raise ValueError("No valid question IDs found in quiz submission.")

    total = len(results)
    percentage = round((correct_count / total) * 100)
    return {
        "scored_without_ai": True,
        "correct_count": correct_count,
        "total_questions": total,
        "percentage": percentage,
        "results": results,
    }


def _tokenize_words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_+#.-]+", (text or "").lower()))


def evaluate_cloud_spoken_answer(
    question_id: str,
    answer_text: str,
    *,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Deterministically evaluate a spoken/typed cloud answer with explanation & resource link."""
    bank = load_cloud_fundamentals_bank(data_path)
    by_id = {q["id"]: q for q in bank["questions"] if q.get("id")}
    qid = (question_id or "").strip()
    if qid not in by_id:
        raise ValueError(f"Unknown question_id '{question_id}'.")

    q = by_id[qid]
    raw_text = (answer_text or "").strip()
    lower_text = raw_text.lower()
    words = _tokenize_words(lower_text)

    concepts = list(q.get("key_concepts", []))
    matched: List[str] = []
    missed: List[str] = []

    for concept in concepts:
        c_lower = concept.lower()
        c_tokens = [tok for tok in _tokenize_words(c_lower) if len(tok) > 2]
        if c_lower in lower_text or (
            c_tokens and sum(t in words for t in c_tokens) >= max(1, (len(c_tokens) + 1) // 2)
        ):
            matched.append(concept)
        else:
            missed.append(concept)

    coverage_pct = round((len(matched) / len(concepts)) * 100) if concepts else 0
    return {
        "scored_without_ai": True,
        "question_id": qid,
        "topic": q["topic"],
        "difficulty": q["difficulty"],
        "matched_concepts": matched,
        "missed_concepts": missed,
        "coverage_pct": coverage_pct,
        "explanation": q["explanation"],
        "resource_title": q["resource_title"],
        "resource_url": q["resource_url"],
    }
