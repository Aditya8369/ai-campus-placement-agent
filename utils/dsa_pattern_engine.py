import json
import os
import random
from typing import Any, Dict, List, Optional


class DSAPatternError(Exception):
    """Raised when DSA pattern lookup or drill inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_dsa_pattern_dataset(dataset_path: Optional[str] = None) -> Dict[str, Any]:
    path = dataset_path or os.path.join("data", "dsa_pattern_cues.json")
    if not os.path.exists(path):
        raise DSAPatternError(
            f"DSA pattern dataset not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def lookup_complexity_for_constraint(
    n_value: Any,
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Maps a problem's input constraint `N` (e.g., `100000` for `N <= 10^5`)
    to the tightest safe Big-O time complexity (`O(N log N) or O(N)`) and
    recommended algorithmic patterns under a standard 1-second (~10^8 ops) limit.
    """
    try:
        n_int = int(float(n_value))
    except (TypeError, ValueError) as exc:
        raise DSAPatternError("Input size N must be a positive integer (e.g., 100000).") from exc

    if n_int <= 0:
        raise DSAPatternError("Input size N must be greater than 0.")

    dataset = load_dsa_pattern_dataset(dataset_path)
    table: List[Dict[str, Any]] = dataset.get("constraint_complexity_table", [])
    sorted_rows = sorted(table, key=lambda r: int(r["max_n"]))

    matched_row = sorted_rows[-1]
    for row in sorted_rows:
        if n_int <= int(row["max_n"]):
            matched_row = row
            break

    return {
        "input_n": n_int,
        "matched_bucket": matched_row,
        "table": sorted_rows,
    }


def search_dsa_patterns(
    search_query: str = "",
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    dataset = load_dsa_pattern_dataset(dataset_path)
    all_patterns: List[Dict[str, Any]] = dataset.get("patterns", [])
    q = (search_query or "").strip().lower()

    if not q:
        filtered = all_patterns
    else:
        filtered = [
            p
            for p in all_patterns
            if q in p["name"].lower()
            or q in p["category"].lower()
            or any(q in cue.lower() for cue in p.get("cues", []))
        ]

    return {
        "query": search_query,
        "total_count": len(all_patterns),
        "matched_count": len(filtered),
        "patterns": filtered,
        "constraint_table": dataset.get("constraint_complexity_table", []),
    }


def generate_cue_identification_drill(
    num_questions: int = 5,
    seed: Optional[int] = None,
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generates a rapid cue-identification drill where candidates read a problem
    statement + constraint hint and select the matching algorithmic pattern from
    4 distinct choices.
    """
    dataset = load_dsa_pattern_dataset(dataset_path)
    patterns: List[Dict[str, Any]] = dataset.get("patterns", [])
    scenarios: List[Dict[str, Any]] = dataset.get("drill_scenarios", [])

    patterns_by_id = {p["id"]: p for p in patterns}
    rng = random.Random(seed)
    count = max(1, min(int(num_questions), len(scenarios)))
    chosen = rng.sample(scenarios, count)

    questions: List[Dict[str, Any]] = []
    for idx, sc in enumerate(chosen, start=1):
        correct_pid = sc["correct_pattern_id"]
        correct_pat = patterns_by_id[correct_pid]

        distractor_ids = [pid for pid in patterns_by_id.keys() if pid != correct_pid]
        rng.shuffle(distractor_ids)
        option_ids = [correct_pid] + distractor_ids[:3]
        rng.shuffle(option_ids)

        options = [
            {
                "pattern_id": pid,
                "label": patterns_by_id[pid]["name"],
                "time_complexity": patterns_by_id[pid]["time_complexity"],
            }
            for pid in option_ids
        ]

        questions.append(
            {
                "question_number": idx,
                "drill_id": sc["id"],
                "constraint_hint": sc["constraint_hint"],
                "scenario_prompt": sc["scenario_prompt"],
                "options": options,
                "target_complexity": correct_pat["time_complexity"],
            }
        )

    return {
        "question_count": len(questions),
        "questions": questions,
    }


def grade_cue_identification_drill(
    submissions: List[Dict[str, Any]],
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    if not isinstance(submissions, list) or len(submissions) == 0:
        raise DSAPatternError("Please submit at least one cue-identification answer.")

    dataset = load_dsa_pattern_dataset(dataset_path)
    patterns_by_id = {p["id"]: p for p in dataset.get("patterns", [])}
    scenarios_by_id = {s["id"]: s for s in dataset.get("drill_scenarios", [])}

    graded: List[Dict[str, Any]] = []
    correct_count = 0

    for idx, entry in enumerate(submissions, start=1):
        if not isinstance(entry, dict):
            raise DSAPatternError(f"Submission #{idx} must be an object.")
        drill_id = str(entry.get("drill_id") or "").strip()
        selected_pid = str(entry.get("selected_pattern_id") or "").strip()

        scenario = scenarios_by_id.get(drill_id)
        if not scenario:
            raise DSAPatternError(f"Unknown drill scenario ID '{drill_id}'.")

        correct_pid = scenario["correct_pattern_id"]
        correct_pat = patterns_by_id[correct_pid]
        selected_pat = patterns_by_id.get(selected_pid)

        is_correct = selected_pid == correct_pid
        if is_correct:
            correct_count += 1

        graded.append(
            {
                "question_number": idx,
                "drill_id": drill_id,
                "is_correct": is_correct,
                "selected_pattern_name": selected_pat["name"] if selected_pat else "Unanswered",
                "correct_pattern_id": correct_pid,
                "correct_pattern_name": correct_pat["name"],
                "time_complexity": correct_pat["time_complexity"],
                "explanation": scenario["explanation"],
            }
        )

    total = len(graded)
    accuracy_pct = round((correct_count / total) * 100.0, 1)
    return {
        "score": correct_count,
        "total": total,
        "accuracy_pct": accuracy_pct,
        "results": graded,
    }
