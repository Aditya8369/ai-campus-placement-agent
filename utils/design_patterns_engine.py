import json
import os
import random
from typing import Any, Dict, List, Optional


class DesignPatternsError(Exception):
    """Raised when OOP design pattern lookup or quiz grading inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_oop_patterns_catalog(catalog_path: Optional[str] = None) -> Dict[str, Any]:
    path = catalog_path or os.path.join("data", "oop_design_patterns.json")
    if not os.path.exists(path):
        raise DesignPatternsError(
            f"OOP design patterns catalog not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def filter_oop_design_patterns(
    gof_category: str = "all",
    search_query: str = "",
    catalog_path: Optional[str] = None,
) -> Dict[str, Any]:
    catalog = load_oop_patterns_catalog(catalog_path)
    categories: Dict[str, str] = catalog.get("gof_categories", {})
    all_patterns: List[Dict[str, Any]] = catalog.get("patterns", [])

    clean_cat = (gof_category or "all").strip()
    if clean_cat.lower() != "all" and clean_cat not in categories:
        raise DesignPatternsError(
            f"Unsupported GoF category '{gof_category}'. "
            f"Valid options: all, {', '.join(categories.keys())}."
        )

    q = (search_query or "").strip().lower()
    matched: List[Dict[str, Any]] = []

    for pat in all_patterns:
        if clean_cat.lower() != "all" and pat.get("gof_category") != clean_cat:
            continue
        if q:
            haystack = " ".join(
                [
                    pat.get("name") or "",
                    pat.get("code_smell_summary") or "",
                    pat.get("refactoring_guide") or "",
                    " ".join(pat.get("solid_principles") or []),
                ]
            ).lower()
            if q not in haystack:
                continue
        matched.append(pat)

    return {
        "gof_category": clean_cat if clean_cat.lower() != "all" else "all",
        "query": search_query,
        "gof_categories": categories,
        "total_count": len(all_patterns),
        "matched_count": len(matched),
        "patterns": matched,
    }


def generate_pattern_refactoring_quiz(
    num_questions: int = 5,
    seed: Optional[int] = None,
    catalog_path: Optional[str] = None,
) -> Dict[str, Any]:
    catalog = load_oop_patterns_catalog(catalog_path)
    patterns: List[Dict[str, Any]] = catalog.get("patterns", [])
    scenarios: List[Dict[str, Any]] = catalog.get("quiz_scenarios", [])

    patterns_by_id = {p["id"]: p for p in patterns}
    rng = random.Random(seed)
    count = max(1, min(int(num_questions), len(scenarios)))
    chosen = rng.sample(scenarios, count)

    questions: List[Dict[str, Any]] = []
    for idx, sc in enumerate(chosen, start=1):
        correct_pid = sc["correct_pattern_id"]
        distractor_ids = [pid for pid in patterns_by_id.keys() if pid != correct_pid]
        rng.shuffle(distractor_ids)
        option_ids = [correct_pid] + distractor_ids[:3]
        rng.shuffle(option_ids)

        questions.append(
            {
                "question_number": idx,
                "quiz_id": sc["id"],
                "prompt": sc["prompt"],
                "options": [
                    {
                        "pattern_id": pid,
                        "label": patterns_by_id[pid]["name"],
                        "gof_category": patterns_by_id[pid]["gof_category"],
                    }
                    for pid in option_ids
                ],
            }
        )

    return {
        "question_count": len(questions),
        "questions": questions,
    }


def grade_pattern_refactoring_quiz(
    submissions: List[Dict[str, Any]],
    catalog_path: Optional[str] = None,
) -> Dict[str, Any]:
    if not isinstance(submissions, list) or len(submissions) == 0:
        raise DesignPatternsError("Please answer at least one refactoring scenario before submitting.")

    catalog = load_oop_patterns_catalog(catalog_path)
    patterns_by_id = {p["id"]: p for p in catalog.get("patterns", [])}
    scenarios_by_id = {s["id"]: s for s in catalog.get("quiz_scenarios", [])}

    results: List[Dict[str, Any]] = []
    correct_count = 0

    for idx, entry in enumerate(submissions, start=1):
        if not isinstance(entry, dict):
            raise DesignPatternsError(f"Submission #{idx} must be an object.")
        quiz_id = str(entry.get("quiz_id") or "").strip()
        selected_pid = str(entry.get("selected_pattern_id") or "").strip()

        sc = scenarios_by_id.get(quiz_id)
        if not sc:
            raise DesignPatternsError(f"Unknown design pattern quiz ID '{quiz_id}'.")

        correct_pid = sc["correct_pattern_id"]
        correct_pat = patterns_by_id[correct_pid]
        selected_pat = patterns_by_id.get(selected_pid)

        is_correct = selected_pid == correct_pid
        if is_correct:
            correct_count += 1

        results.append(
            {
                "question_number": idx,
                "quiz_id": quiz_id,
                "is_correct": is_correct,
                "selected_pattern_name": selected_pat["name"] if selected_pat else "Unanswered",
                "correct_pattern_id": correct_pid,
                "correct_pattern_name": correct_pat["name"],
                "solid_principles": correct_pat.get("solid_principles", []),
                "explanation": sc["explanation"],
            }
        )

    total = len(results)
    accuracy_pct = round((correct_count / total) * 100.0, 1)
    return {
        "score": correct_count,
        "total": total,
        "accuracy_pct": accuracy_pct,
        "results": results,
    }
