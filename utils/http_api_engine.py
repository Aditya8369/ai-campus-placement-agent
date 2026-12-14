import json
import os
import random
from typing import Any, Dict, List, Optional


class HttpApiDrillError(Exception):
    """Raised when HTTP/REST scenario filtering or grading inputs are invalid."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_http_api_dataset(dataset_path: Optional[str] = None) -> Dict[str, Any]:
    path = dataset_path or os.path.join("data", "http_api_scenarios.json")
    if not os.path.exists(path):
        raise HttpApiDrillError(
            f"HTTP/REST scenario dataset not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def get_http_api_drill_scenarios(
    category: str = "all",
    shuffle: bool = False,
    seed: Optional[int] = None,
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Returns curated HTTP/REST real-world API bug & edge-case scenarios filtered
    by category (`all`, `status_codes`, `methods_idempotency`, `caching_headers`,
    `gateway_resilience`), stripping answer keys and RFC explanations from client output.
    """
    dataset = load_http_api_dataset(dataset_path)
    categories: Dict[str, str] = dataset.get("categories", {})
    all_scenarios: List[Dict[str, Any]] = dataset.get("scenarios", [])

    clean_cat = (category or "all").strip().lower()
    if clean_cat != "all" and clean_cat not in categories:
        raise HttpApiDrillError(
            f"Unsupported HTTP drill category '{category}'. "
            f"Valid options: all, {', '.join(categories.keys())}."
        )

    pool = [
        sc for sc in all_scenarios if clean_cat == "all" or sc.get("category") == clean_cat
    ]
    if shuffle:
        rng = random.Random(seed)
        pool = list(pool)
        rng.shuffle(pool)

    client_items: List[Dict[str, Any]] = []
    for idx, sc in enumerate(pool, start=1):
        cat_key = sc["category"]
        client_items.append(
            {
                "scenario_number": idx,
                "id": sc["id"],
                "category": cat_key,
                "category_label": categories.get(cat_key, cat_key),
                "difficulty": sc.get("difficulty", "Medium"),
                "title": sc["title"],
                "api_bug_context": sc["api_bug_context"],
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


def grade_http_api_drill(
    submissions: List[Dict[str, Any]],
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Grades candidate answers against the canonical HTTP/REST scenario dataset,
    returning instant score feedback, per-category accuracy, and RFC-grounded
    explanations for every scenario.
    """
    if not isinstance(submissions, list) or len(submissions) == 0:
        raise HttpApiDrillError("Please answer at least one HTTP/REST scenario before submitting.")

    dataset = load_http_api_dataset(dataset_path)
    categories: Dict[str, str] = dataset.get("categories", {})
    scenarios_by_id: Dict[str, Dict[str, Any]] = {
        sc["id"]: sc for sc in dataset.get("scenarios", [])
    }

    category_stats: Dict[str, Dict[str, Any]] = {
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
            raise HttpApiDrillError(f"Submission #{idx} must be an object.")

        sc_id = str(item.get("scenario_id") or item.get("id") or "").strip()
        sc = scenarios_by_id.get(sc_id)
        if not sc:
            raise HttpApiDrillError(f"Unknown HTTP/REST scenario ID '{sc_id}'.")

        raw_sel = item.get("selected_index")
        selected_idx: Optional[int]
        if raw_sel is None or str(raw_sel).strip() == "":
            selected_idx = None
        else:
            try:
                selected_idx = int(raw_sel)
            except (TypeError, ValueError) as exc:
                raise HttpApiDrillError("selected_index must be an integer option index.") from exc

        correct_idx = int(sc["correct_index"])
        options = sc.get("options", [])
        is_correct = (selected_idx is not None) and (selected_idx == correct_idx)
        if is_correct:
            correct_count += 1

        cat_key = sc["category"]
        bucket = category_stats.setdefault(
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
                "scenario_number": idx,
                "id": sc_id,
                "title": sc["title"],
                "category": cat_key,
                "category_label": categories.get(cat_key, cat_key),
                "is_correct": is_correct,
                "selected_index": selected_idx,
                "selected_text": selected_text,
                "correct_index": correct_idx,
                "correct_text": correct_text,
                "rfc_reference": sc.get("rfc_reference", "RFC 9110"),
                "explanation": sc.get("explanation", ""),
            }
        )

    for stats in category_stats.values():
        if stats["total"] > 0:
            stats["accuracy_pct"] = round((stats["correct"] / stats["total"]) * 100.0, 1)

    total_scenarios = len(results)
    accuracy_pct = round((correct_count / total_scenarios) * 100.0, 1)

    if accuracy_pct >= 85.0:
        verdict = "Production-Grade REST Fluency — Strong grasp of RFC 9110/9111 semantics."
    elif accuracy_pct >= 60.0:
        verdict = "Solid Backend Foundation — Review the RFC notes on missed edge cases below."
    else:
        verdict = "Review Recommended — Study idempotency, status codes, and caching headers below."

    return {
        "score": correct_count,
        "total": total_scenarios,
        "accuracy_pct": accuracy_pct,
        "verdict": verdict,
        "category_breakdown": [s for s in category_stats.values() if s["total"] > 0],
        "results": results,
    }
