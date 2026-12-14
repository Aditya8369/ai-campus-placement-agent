import json
import os
import random
from typing import Any, Dict, List, Optional

DEFAULT_SECONDS_PER_QUESTION = 60
DEFAULT_QUIZ_COUNT = 8


class AptitudeTrainerError(Exception):
    """Raised when aptitude quiz generation or grading inputs are invalid."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_aptitude_question_bank(bank_path: Optional[str] = None) -> Dict[str, Any]:
    path = bank_path or os.path.join("data", "aptitude_questions.json")
    if not os.path.exists(path):
        raise AptitudeTrainerError(f"Aptitude question bank not found at '{path}'.", status_code=500)
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def generate_timed_aptitude_quiz(
    section_filter: str = "all",
    num_questions: int = DEFAULT_QUIZ_COUNT,
    seed: Optional[int] = None,
    bank_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Builds a timed aptitude mock test across `all` sections or a single section
    (`quantitative`, `logical`, `data_interpretation`), stripping answer keys
    and explanations from the client payload.
    """
    bank = load_aptitude_question_bank(bank_path)
    sections_map: Dict[str, str] = bank.get("sections", {})
    all_questions: List[Dict[str, Any]] = bank.get("questions", [])
    sec_per_q = int(bank.get("default_seconds_per_question", DEFAULT_SECONDS_PER_QUESTION))

    clean_sec = (section_filter or "all").strip().lower()
    if clean_sec != "all" and clean_sec not in sections_map:
        raise AptitudeTrainerError(
            f"Unsupported aptitude section '{section_filter}'. "
            f"Valid options: all, {', '.join(sections_map.keys())}."
        )

    pool = [
        q for q in all_questions if clean_sec == "all" or q.get("section") == clean_sec
    ]
    if not pool:
        raise AptitudeTrainerError("No questions available for the selected section.", status_code=404)

    rng = random.Random(seed)
    count = max(1, min(int(num_questions), len(pool)))
    chosen = rng.sample(pool, count)

    client_questions: List[Dict[str, Any]] = []
    for idx, q in enumerate(chosen, start=1):
        sec_key = q["section"]
        client_questions.append(
            {
                "question_number": idx,
                "id": q["id"],
                "section": sec_key,
                "section_label": sections_map.get(sec_key, sec_key),
                "topic": q.get("topic", ""),
                "difficulty": q.get("difficulty", "Medium"),
                "prompt": q["prompt"],
                "options": [
                    {"index": opt_i, "text": opt_text}
                    for opt_i, opt_text in enumerate(q.get("options", []))
                ],
            }
        )

    time_limit_seconds = count * sec_per_q
    return {
        "section_filter": clean_sec,
        "sections": sections_map,
        "question_count": count,
        "seconds_per_question_budget": sec_per_q,
        "time_limit_seconds": time_limit_seconds,
        "questions": client_questions,
    }


def grade_aptitude_quiz(
    submissions: List[Dict[str, Any]],
    total_seconds_spent: Any = 0,
    bank_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Grades a student's timed aptitude test and computes:
      - Overall accuracy (%) and score
      - Per-section accuracy breakdowns (`Quantitative Aptitude`, `Logical Reasoning`, `Data Interpretation`)
      - Step-by-step solution explanations for every question
      - Pacing telemetry (`total_seconds`, `avg_seconds_per_question`, `pacing_status`)
    """
    if not isinstance(submissions, list) or len(submissions) == 0:
        raise AptitudeTrainerError("Please submit at least one quiz question for grading.")

    bank = load_aptitude_question_bank(bank_path)
    sections_map: Dict[str, str] = bank.get("sections", {})
    budget_per_q = int(bank.get("default_seconds_per_question", DEFAULT_SECONDS_PER_QUESTION))
    q_by_id: Dict[str, Dict[str, Any]] = {
        q["id"]: q for q in bank.get("questions", [])
    }

    try:
        elapsed_sec = max(0.0, float(total_seconds_spent or 0.0))
    except (TypeError, ValueError) as exc:
        raise AptitudeTrainerError("total_seconds_spent must be a non-negative number.") from exc

    section_stats: Dict[str, Dict[str, Any]] = {
        sec_key: {
            "section": sec_key,
            "section_label": sec_label,
            "attempted": 0,
            "total": 0,
            "correct": 0,
            "accuracy_pct": 0.0,
        }
        for sec_key, sec_label in sections_map.items()
    }

    graded_questions: List[Dict[str, Any]] = []
    total_correct = 0

    for idx, item in enumerate(submissions, start=1):
        if not isinstance(item, dict):
            raise AptitudeTrainerError(f"Submission #{idx} must be an object.")

        qid = str(item.get("question_id") or item.get("id") or "").strip()
        q_obj = q_by_id.get(qid)
        if not q_obj:
            raise AptitudeTrainerError(f"Unknown aptitude question ID '{qid}'.")

        raw_sel = item.get("selected_index")
        selected_idx: Optional[int]
        if raw_sel is None or str(raw_sel).strip() == "":
            selected_idx = None
        else:
            try:
                selected_idx = int(raw_sel)
            except (TypeError, ValueError) as exc:
                raise AptitudeTrainerError("selected_index must be an integer option index.") from exc

        correct_idx = int(q_obj["correct_index"])
        options = q_obj.get("options", [])
        is_correct = (selected_idx is not None) and (selected_idx == correct_idx)
        if is_correct:
            total_correct += 1

        sec_key = q_obj["section"]
        bucket = section_stats.setdefault(
            sec_key,
            {
                "section": sec_key,
                "section_label": sections_map.get(sec_key, sec_key),
                "attempted": 0,
                "total": 0,
                "correct": 0,
                "accuracy_pct": 0.0,
            },
        )
        bucket["total"] += 1
        if selected_idx is not None:
            bucket["attempted"] += 1
        if is_correct:
            bucket["correct"] += 1

        selected_text = (
            options[selected_idx]
            if (selected_idx is not None and 0 <= selected_idx < len(options))
            else "Unanswered"
        )
        correct_text = options[correct_idx] if 0 <= correct_idx < len(options) else ""
        from utils.question_timing_service import coerce_question_seconds
        q_time_spent = coerce_question_seconds(item.get("time_spent_seconds"))

        graded_questions.append(
            {
                "question_number": idx,
                "id": qid,
                "section": sec_key,
                "section_label": sections_map.get(sec_key, sec_key),
                "topic": q_obj.get("topic", ""),
                "prompt": q_obj["prompt"],
                "options": options,
                "selected_index": selected_idx,
                "selected_text": selected_text,
                "correct_index": correct_idx,
                "correct_text": correct_text,
                "is_correct": is_correct,
                "time_spent_seconds": q_time_spent,
                "explanation": q_obj.get("explanation", ""),
            }
        )

    for sec_key, stats in section_stats.items():
        if stats["total"] > 0:
            stats["accuracy_pct"] = round((stats["correct"] / stats["total"]) * 100.0, 1)

    total_questions = len(graded_questions)
    overall_accuracy_pct = round((total_correct / total_questions) * 100.0, 1)
    avg_seconds_per_q = round(elapsed_sec / total_questions, 1) if total_questions > 0 else 0.0

    if avg_seconds_per_q == 0.0:
        pacing_verdict = "Untimed / Instant Submission"
    elif avg_seconds_per_q <= budget_per_q * 0.75:
        pacing_verdict = f"Fast Pace ({avg_seconds_per_q}s/q vs. {budget_per_q}s budget)"
    elif avg_seconds_per_q <= budget_per_q:
        pacing_verdict = f"On-Target OA Pace ({avg_seconds_per_q}s/q vs. {budget_per_q}s budget)"
    else:
        pacing_verdict = f"Slow Pace — Risk of Timeout ({avg_seconds_per_q}s/q vs. {budget_per_q}s budget)"

    from utils.question_timing_service import analyze_question_timing
    timing_analysis = analyze_question_timing(
        [
            {
                "question_number": gq["question_number"],
                "question_id": gq["id"],
                "section": gq["section"],
                "section_label": gq["section_label"],
                "topic": gq["topic"],
                "prompt": gq["prompt"],
                "is_correct": gq["is_correct"],
                "attempted": gq["selected_index"] is not None,
                "time_spent_seconds": gq["time_spent_seconds"],
            }
            for gq in graded_questions
        ],
        target_seconds_per_question=float(budget_per_q),
    )

    return {
        "score": total_correct,
        "total_questions": total_questions,
        "overall_accuracy_pct": overall_accuracy_pct,
        "pacing": {
            "total_seconds": round(elapsed_sec, 1),
            "avg_seconds_per_question": avg_seconds_per_q,
            "target_seconds_per_question": budget_per_q,
            "pacing_verdict": pacing_verdict,
        },
        "section_breakdown": list(section_stats.values()),
        "timing_analysis": timing_analysis,
        "results": graded_questions,
    }
