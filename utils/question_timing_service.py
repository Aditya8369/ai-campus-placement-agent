"""
Question-Level Time and Accuracy Analysis Service (#1218)
==========================================================
Records per-question elapsed time alongside submission results and builds:
- Chronological per-question timeline with pacing tags
- Topics sorted by time cost per correct answer
- Slow-and-wrong and rushed-and-wrong question callouts
- One concrete pacing target per section based on observed pattern
- Graceful fallback message when timing data was not recorded
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


def coerce_question_seconds(raw_value: Any) -> Optional[float]:
    """Parse an optional non-negative per-question duration in seconds."""
    if raw_value is None or isinstance(raw_value, bool) or str(raw_value).strip() == "":
        return None
    try:
        val = float(raw_value)
    except (TypeError, ValueError):
        return None
    if val < 0:
        val = 0.0
    if val > 3600.0:
        val = 3600.0
    return round(val, 1)


def analyze_question_timing(
    question_records: List[Dict[str, Any]],
    *,
    target_seconds_per_question: float = 60.0,
) -> Dict[str, Any]:
    """
    Compute per-question timing timeline, topics ranked by time per correct answer,
    slow/rushed wrong questions, and concrete per-section pacing targets.
    Handles missing timing data gracefully.
    """
    target_sec = max(15.0, float(target_seconds_per_question or 60.0))
    total_questions = len(question_records)

    timed_values: List[float] = []
    normalized_items: List[Dict[str, Any]] = []

    for idx, rec in enumerate(question_records, start=1):
        t_val = coerce_question_seconds(rec.get("time_spent_seconds"))
        if t_val is not None:
            timed_values.append(t_val)
        normalized_items.append(
            {
                "question_number": int(rec.get("question_number") or idx),
                "question_id": str(rec.get("question_id") or rec.get("id") or f"q_{idx}"),
                "section": str(rec.get("section") or rec.get("category") or "general"),
                "section_label": str(
                    rec.get("section_label")
                    or rec.get("category_label")
                    or str(rec.get("section") or rec.get("category") or "General").replace("_", " ").title()
                ),
                "topic": str(rec.get("topic") or "General"),
                "prompt": str(rec.get("prompt") or rec.get("question") or ""),
                "is_correct": bool(rec.get("is_correct", False)),
                "attempted": bool(rec.get("attempted", rec.get("selected_index") is not None or rec.get("user_answer") is not None)),
                "time_spent_seconds": t_val,
            }
        )

    has_timing_data = bool(timed_values) and sum(timed_values) > 0
    if not has_timing_data:
        return {
            "has_timing_data": False,
            "total_questions": total_questions,
            "timed_question_count": 0,
            "total_tracked_seconds": 0.0,
            "avg_seconds_per_question": 0.0,
            "target_seconds_per_question": round(target_sec, 1),
            "empty_message": (
                "Per-question timing data was not recorded for this attempt. "
                "Complete a timed mock session to unlock your question-by-question pacing timeline and section targets."
            ),
            "timeline": [],
            "topics_by_time_per_correct": [],
            "slow_wrong_questions": [],
            "rushed_wrong_questions": [],
            "section_pacing_targets": [],
        }

    total_tracked = round(sum(timed_values), 1)
    avg_sec = round(total_tracked / len(timed_values), 1)
    slow_cutoff = round(max(target_sec, avg_sec) * 1.25, 1)
    rush_cutoff = round(min(15.0, max(5.0, min(target_sec, avg_sec) * 0.4)), 1)

    timeline: List[Dict[str, Any]] = []
    slow_wrong_questions: List[Dict[str, Any]] = []
    rushed_wrong_questions: List[Dict[str, Any]] = []
    topic_buckets: Dict[str, Dict[str, Any]] = {}
    section_buckets: Dict[str, Dict[str, Any]] = {}

    for item in normalized_items:
        t_val = item["time_spent_seconds"]
        t_eff = t_val if t_val is not None else 0.0
        is_correct = item["is_correct"]
        attempted = item["attempted"]

        if t_val is None:
            status_tag = "untimed"
            status_label = "Untimed"
        elif not attempted:
            status_tag = "unattempted"
            status_label = "Skipped"
        elif is_correct:
            if t_eff >= slow_cutoff:
                status_tag = "correct_slow"
                status_label = "Correct (Slow)"
            else:
                status_tag = "correct_on_pace"
                status_label = "Correct (On Pace)"
        else:
            if t_eff >= slow_cutoff:
                status_tag = "slow_wrong"
                status_label = "Long Time & Wrong"
            elif t_eff <= rush_cutoff:
                status_tag = "rushed_wrong"
                status_label = "Rushed & Wrong"
            else:
                status_tag = "wrong"
                status_label = "Incorrect"

        entry = {
            **item,
            "status_tag": status_tag,
            "status_label": status_label,
        }
        timeline.append(entry)

        if status_tag == "slow_wrong":
            slow_wrong_questions.append(entry)
        elif status_tag == "rushed_wrong":
            rushed_wrong_questions.append(entry)

        # Topic aggregation (only include timed questions in timing averages)
        t_key = item["topic"]
        t_bucket = topic_buckets.setdefault(
            t_key,
            {
                "topic": t_key,
                "section_label": item["section_label"],
                "question_count": 0,
                "timed_count": 0,
                "correct_count": 0,
                "wrong_count": 0,
                "total_time_seconds": 0.0,
            },
        )
        t_bucket["question_count"] += 1
        if is_correct:
            t_bucket["correct_count"] += 1
        elif attempted:
            t_bucket["wrong_count"] += 1
        if t_val is not None:
            t_bucket["timed_count"] += 1
            t_bucket["total_time_seconds"] = round(t_bucket["total_time_seconds"] + t_val, 1)

        # Section aggregation
        s_key = item["section"]
        s_bucket = section_buckets.setdefault(
            s_key,
            {
                "section": s_key,
                "section_label": item["section_label"],
                "question_count": 0,
                "timed_count": 0,
                "correct_count": 0,
                "total_time_seconds": 0.0,
                "slow_wrong_count": 0,
                "rushed_wrong_count": 0,
            },
        )
        s_bucket["question_count"] += 1
        if is_correct:
            s_bucket["correct_count"] += 1
        if t_val is not None:
            s_bucket["timed_count"] += 1
            s_bucket["total_time_seconds"] = round(s_bucket["total_time_seconds"] + t_val, 1)
        if status_tag == "slow_wrong":
            s_bucket["slow_wrong_count"] += 1
        elif status_tag == "rushed_wrong":
            s_bucket["rushed_wrong_count"] += 1

    topics_ranked: List[Dict[str, Any]] = []
    for t_bucket in topic_buckets.values():
        corr = t_bucket["correct_count"]
        tot_t = t_bucket["total_time_seconds"]
        t_count = t_bucket["timed_count"]
        avg_q = round(tot_t / t_count, 1) if t_count > 0 else 0.0
        time_per_correct = round(tot_t / corr, 1) if corr > 0 else None
        topics_ranked.append(
            {
                **t_bucket,
                "avg_time_per_question": avg_q,
                "time_per_correct_seconds": time_per_correct,
                "display_time_per_correct": (
                    f"{time_per_correct}s / correct" if time_per_correct is not None else f"{tot_t}s (0 correct)"
                ),
            }
        )

    # Rank topics by highest time cost per correct answer first (0 correct with highest time = top priority)
    topics_ranked.sort(
        key=lambda x: (
            0 if x["time_per_correct_seconds"] is None else 1,
            -(x["time_per_correct_seconds"] if x["time_per_correct_seconds"] is not None else x["total_time_seconds"]),
            x["topic"].lower(),
        )
    )

    section_pacing_targets: List[Dict[str, Any]] = []
    for s_bucket in section_buckets.values():
        q_cnt = s_bucket["question_count"]
        t_cnt = s_bucket["timed_count"]
        s_avg = round(s_bucket["total_time_seconds"] / t_cnt, 1) if t_cnt > 0 else 0.0
        acc = round((s_bucket["correct_count"] / q_cnt) * 100.0, 1) if q_cnt > 0 else 0.0
        slow_w = s_bucket["slow_wrong_count"]
        rushed_w = s_bucket["rushed_wrong_count"]
        sec_label = s_bucket["section_label"]

        if rushed_w > slow_w and rushed_w > 0 and acc < 75.0:
            recommended = int(round(min(target_sec, max(35.0, target_sec * 0.85))))
            recommendation = (
                f"Slow down slightly in {sec_label}: target ~{recommended}s/question "
                f"(currently {s_avg}s avg with {rushed_w} rushed error(s))."
            )
            pattern = "rushed"
        elif slow_w > 0 or s_avg > target_sec * 1.15:
            recommended = int(round(max(30.0, min(target_sec, s_avg * 0.8 if s_avg > 0 else target_sec))))
            recommendation = (
                f"Cap each question at {recommended}s in {sec_label} "
                f"(currently {s_avg}s avg, {slow_w} slow wrong) and mark tough ones for review."
            )
            pattern = "over_time"
        else:
            recommended = int(round(target_sec))
            recommendation = (
                f"Maintain ~{recommended}s/question in {sec_label} "
                f"(current pace {s_avg}s/question with {acc}% accuracy)."
            )
            pattern = "balanced"

        section_pacing_targets.append(
            {
                "section": s_bucket["section"],
                "section_label": sec_label,
                "question_count": q_cnt,
                "accuracy_pct": acc,
                "avg_seconds_per_question": s_avg,
                "slow_wrong_count": slow_w,
                "rushed_wrong_count": rushed_w,
                "pattern": pattern,
                "recommended_seconds_per_question": recommended,
                "recommendation": recommendation,
            }
        )

    return {
        "has_timing_data": True,
        "total_questions": total_questions,
        "timed_question_count": len(timed_values),
        "total_tracked_seconds": total_tracked,
        "avg_seconds_per_question": avg_sec,
        "target_seconds_per_question": round(target_sec, 1),
        "slow_threshold_seconds": slow_cutoff,
        "rush_threshold_seconds": rush_cutoff,
        "empty_message": "",
        "timeline": timeline,
        "topics_by_time_per_correct": topics_ranked,
        "slow_wrong_questions": slow_wrong_questions,
        "rushed_wrong_questions": rushed_wrong_questions,
        "section_pacing_targets": section_pacing_targets,
    }
