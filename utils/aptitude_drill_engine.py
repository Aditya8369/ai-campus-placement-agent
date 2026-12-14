import json
import os
import random
from typing import Any, Dict, List, Optional

DEFAULT_DRILL_SECONDS = 480


class AptitudeDrillError(Exception):
    """Raised when aptitude drill topic filter or submission inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_aptitude_question_bank(bank_path: Optional[str] = None) -> Dict[str, Any]:
    path = bank_path or os.path.join("data", "aptitude_question_bank.json")
    if not os.path.exists(path):
        raise AptitudeDrillError(
            f"Aptitude question bank not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def get_aptitude_drill_questions(
    category: str = "all",
    shuffle: bool = False,
    seed: Optional[int] = None,
    bank_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Returns quantitative & logical OA drill questions filtered by topic
    (`all`, `percentages_profit_loss`, `probability_pnc`, `time_speed_distance`,
    `data_interpretation`), stripping canonical answer keys and shortcut steps.
    """
    bank = load_aptitude_question_bank(bank_path)
    categories: Dict[str, str] = bank.get("categories", {})
    all_questions: List[Dict[str, Any]] = bank.get("questions", [])

    clean_cat = (category or "all").strip().lower()
    if clean_cat != "all" and clean_cat not in categories:
        raise AptitudeDrillError(
            f"Unsupported aptitude topic '{category}'. "
            f"Valid options: all, {', '.join(categories.keys())}."
        )

    pool = [
        q for q in all_questions if clean_cat == "all" or q.get("category") == clean_cat
    ]
    if shuffle:
        rng = random.Random(seed)
        pool = list(pool)
        rng.shuffle(pool)

    client_questions: List[Dict[str, Any]] = []
    for idx, q in enumerate(pool, start=1):
        cat_key = q["category"]
        client_questions.append(
            {
                "question_number": idx,
                "id": q["id"],
                "category": cat_key,
                "category_label": categories.get(cat_key, cat_key),
                "difficulty": q.get("difficulty", "Medium"),
                "prompt": q["prompt"],
                "options": [
                    {"index": opt_i, "text": opt_txt}
                    for opt_i, opt_txt in enumerate(q.get("options", []))
                ],
            }
        )

    recommended_seconds = max(120, len(client_questions) * 60)

    return {
        "category": clean_cat,
        "categories": categories,
        "question_count": len(client_questions),
        "recommended_seconds": recommended_seconds,
        "questions": client_questions,
    }


def grade_aptitude_drill(
    submissions: List[Dict[str, Any]],
    elapsed_seconds: Optional[int] = None,
    bank_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Grades timed quantitative & logical OA drill answers, returning overall score,
    average seconds per question, per-topic accuracy, and step-by-step shortcut solutions.
    """
    if not isinstance(submissions, list) or len(submissions) == 0:
        raise AptitudeDrillError(
            "Please submit at least one aptitude question response."
        )

    bank = load_aptitude_question_bank(bank_path)
    categories: Dict[str, str] = bank.get("categories", {})
    questions_by_id: Dict[str, Dict[str, Any]] = {
        q["id"]: q for q in bank.get("questions", [])
    }

    topic_stats: Dict[str, Dict[str, Any]] = {
        cat_key: {
            "category": cat_key,
            "category_label": cat_label,
            "total": 0,
            "correct": 0,
            "accuracy_pct": 0.0,
        }
        for cat_key, cat_label in categories.items()
    }

    results: List[Dict[str, Any]] = []
    correct_count = 0

    for idx, item in enumerate(submissions, start=1):
        if not isinstance(item, dict):
            raise AptitudeDrillError(f"Submission #{idx} must be an object.")

        qid = str(item.get("question_id") or item.get("id") or "").strip()
        q = questions_by_id.get(qid)
        if not q:
            raise AptitudeDrillError(f"Unknown aptitude question ID '{qid}'.")

        raw_sel = item.get("selected_index")
        selected_idx: Optional[int]
        if raw_sel is None or str(raw_sel).strip() == "":
            selected_idx = None
        else:
            try:
                selected_idx = int(raw_sel)
            except (TypeError, ValueError) as exc:
                raise AptitudeDrillError("selected_index must be an integer option index.") from exc

        correct_idx = int(q["correct_index"])
        options = q.get("options", [])
        is_correct = (selected_idx is not None) and (selected_idx == correct_idx)
        if is_correct:
            correct_count += 1

        cat_key = q["category"]
        bucket = topic_stats.setdefault(
            cat_key,
            {
                "category": cat_key,
                "category_label": categories.get(cat_key, cat_key),
                "total": 0,
                "correct": 0,
                "accuracy_pct": 0.0,
            },
        )
        bucket["total"] += 1
        if is_correct:
            bucket["correct"] += 1

        selected_text = (
            options[selected_idx]
            if (selected_idx is not None and 0 <= selected_idx < len(options))
            else "Unanswered"
        )
        correct_text = options[correct_idx] if 0 <= correct_idx < len(options) else ""

        results.append(
            {
                "question_number": idx,
                "id": qid,
                "category": cat_key,
                "category_label": categories.get(cat_key, cat_key),
                "is_correct": is_correct,
                "selected_index": selected_idx,
                "selected_text": selected_text,
                "correct_index": correct_idx,
                "correct_text": correct_text,
                "shortcut_steps": q.get("shortcut_steps", []),
            }
        )

    for st in topic_stats.values():
        if st["total"] > 0:
            st["accuracy_pct"] = round((st["correct"] / st["total"]) * 100.0, 1)

    total_q = len(results)
    accuracy_pct = round((correct_count / total_q) * 100.0, 1)

    clean_elapsed = max(1, int(elapsed_seconds)) if elapsed_seconds is not None else total_q * 45
    avg_sec_per_q = round(clean_elapsed / total_q, 1)

    if accuracy_pct >= 80.0 and avg_sec_per_q <= 65.0:
        pace_verdict = "OA Shortlist Pace — High accuracy within the 60s/question benchmark."
    elif accuracy_pct >= 60.0:
        pace_verdict = "Solid Foundation — Apply the multiplier and ratio shortcuts below to shave 15–20s per question."
    else:
        pace_verdict = "Practice Recommended — Drill the step-by-step shortcut formulas below before timed OAs."

    return {
        "score": correct_count,
        "total": total_q,
        "accuracy_pct": accuracy_pct,
        "elapsed_seconds": clean_elapsed,
        "avg_seconds_per_question": avg_sec_per_q,
        "pace_verdict": pace_verdict,
        "topic_breakdown": [s for s in topic_stats.values() if s["total"] > 0],
        "results": results,
    }
