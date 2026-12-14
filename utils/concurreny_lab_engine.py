import json
import os
from typing import Any, Dict, List, Optional


class ConcurrencyLabError(Exception):
    """Raised when concurrency lab scenario lookup or grading inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_concurrency_dataset(dataset_path: Optional[str] = None) -> Dict[str, Any]:
    path = dataset_path or os.path.join("data", "concurrency_scenarios.json")
    if not os.path.exists(path):
        raise ConcurrencyLabError(
            f"Concurrency scenario dataset not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def get_concurrency_scenarios(
    category: str = "all",
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Returns concurrency, threading, and deadlock scenarios filtered by category
    (`all`, `race_condition`, `deadlock`, `starvation`, `coordination`), stripping
    canonical answers and fixed code from initial client payloads.
    """
    dataset = load_concurrency_dataset(dataset_path)
    categories: Dict[str, str] = dataset.get("categories", {})
    all_scenarios: List[Dict[str, Any]] = dataset.get("scenarios", [])

    clean_cat = (category or "all").strip().lower()
    if clean_cat != "all" and clean_cat not in categories:
        raise ConcurrencyLabError(
            f"Unsupported concurrency category '{category}'. "
            f"Valid options: all, {', '.join(categories.keys())}."
        )

    filtered = [
        sc for sc in all_scenarios if clean_cat == "all" or sc.get("category") == clean_cat
    ]

    client_items: List[Dict[str, Any]] = []
    for idx, sc in enumerate(filtered, start=1):
        cat_key = sc["category"]
        client_items.append(
            {
                "scenario_number": idx,
                "id": sc["id"],
                "category": cat_key,
                "category_label": categories.get(cat_key, cat_key),
                "difficulty": sc.get("difficulty", "Medium"),
                "title": sc["title"],
                "python_buggy": sc["python_buggy"],
                "java_buggy": sc["java_buggy"],
                "question": sc["question"],
                "options": [
                    {"index": opt_i, "text": opt_txt}
                    for opt_i, opt_txt in enumerate(sc.get("options", []))
                ],
            }
        )

    return {
        "category": clean_cat,
        "categories": categories,
        "scenario_count": len(client_items),
        "scenarios": client_items,
    }


def grade_concurrency_lab_submissions(
    submissions: List[Dict[str, Any]],
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Grades diagnostic concurrency quiz answers and returns side-by-side broken vs.
    thread-safe Python & Java fixes plus step-by-step walkthroughs.
    """
    if not isinstance(submissions, list) or len(submissions) == 0:
        raise ConcurrencyLabError(
            "Please answer at least one concurrency scenario before submitting."
        )

    dataset = load_concurrency_dataset(dataset_path)
    categories: Dict[str, str] = dataset.get("categories", {})
    scenarios_by_id: Dict[str, Dict[str, Any]] = {
        sc["id"]: sc for sc in dataset.get("scenarios", [])
    }

    results: List[Dict[str, Any]] = []
    correct_count = 0

    for idx, entry in enumerate(submissions, start=1):
        if not isinstance(entry, dict):
            raise ConcurrencyLabError(f"Submission #{idx} must be an object.")

        sc_id = str(entry.get("scenario_id") or entry.get("id") or "").strip()
        sc = scenarios_by_id.get(sc_id)
        if not sc:
            raise ConcurrencyLabError(f"Unknown concurrency scenario ID '{sc_id}'.")

        raw_sel = entry.get("selected_index")
        selected_idx: Optional[int]
        if raw_sel is None or str(raw_sel).strip() == "":
            selected_idx = None
        else:
            try:
                selected_idx = int(raw_sel)
            except (TypeError, ValueError) as exc:
                raise ConcurrencyLabError("selected_index must be an integer.") from exc

        correct_idx = int(sc["correct_index"])
        options = sc.get("options", [])
        is_correct = (selected_idx is not None) and (selected_idx == correct_idx)
        if is_correct:
            correct_count += 1

        results.append(
            {
                "scenario_number": idx,
                "id": sc_id,
                "title": sc["title"],
                "category": sc["category"],
                "category_label": categories.get(sc["category"], sc["category"]),
                "bug_classification": sc.get("bug_classification", ""),
                "is_correct": is_correct,
                "selected_index": selected_idx,
                "correct_index": correct_idx,
                "correct_text": options[correct_idx] if 0 <= correct_idx < len(options) else "",
                "step_by_step_fix": sc.get("step_by_step_fix", []),
                "python_buggy": sc.get("python_buggy", ""),
                "python_fixed": sc.get("python_fixed", ""),
                "java_buggy": sc.get("java_buggy", ""),
                "java_fixed": sc.get("java_fixed", ""),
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
