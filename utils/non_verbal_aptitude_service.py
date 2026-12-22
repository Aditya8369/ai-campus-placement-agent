"""
Non-Verbal Reasoning Aptitude Service (#2370)
=============================================
Serves curated inline-SVG Figure Series, Odd-One-Out, and Mirror Image
reasoning questions tagged by subtype and difficulty, with screen-reader text
alternatives and deterministic pattern explanations after each answer.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

_DATA_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "non_verbal_aptitude_questions.json"
)
VALID_DIFFICULTIES = ("easy", "medium", "hard")
VALID_SUBTYPES = ("figure_series", "odd_one_out", "mirror_image")


def load_non_verbal_bank(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load the curated inline-SVG non-verbal reasoning question bank JSON."""
    path = Path(data_path) if data_path else _DATA_PATH
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    return {
        "schema_version": str(payload.get("schema_version", "1.0")),
        "last_reviewed": str(payload.get("last_reviewed", "")),
        "subtypes": list(payload.get("subtypes", [])),
        "questions": list(payload.get("questions", [])),
    }


def get_non_verbal_catalog(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return subtype metadata, difficulty tags, and question counts."""
    bank = load_non_verbal_bank(data_path)
    questions = bank["questions"]

    subtype_counts: Dict[str, int] = {}
    difficulty_counts: Dict[str, int] = {d: 0 for d in VALID_DIFFICULTIES}
    for q in questions:
        sub = str(q.get("subtype", ""))
        diff = str(q.get("difficulty", "")).lower()
        subtype_counts[sub] = subtype_counts.get(sub, 0) + 1
        if diff in difficulty_counts:
            difficulty_counts[diff] += 1

    enriched_subtypes = [
        {**sub, "question_count": subtype_counts.get(str(sub.get("key", "")), 0)}
        for sub in bank["subtypes"]
    ]

    return {
        "last_reviewed": bank["last_reviewed"],
        "subtypes": enriched_subtypes,
        "difficulties": list(VALID_DIFFICULTIES),
        "total_questions": len(questions),
        "subtype_counts": subtype_counts,
        "difficulty_counts": difficulty_counts,
        "default_seconds_per_question": 45,
    }


def filter_non_verbal_questions(
    subtype: Optional[str] = None,
    difficulty: Optional[str] = None,
    *,
    include_answers: bool = True,
    data_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Filter non-verbal SVG questions by subtype and/or difficulty."""
    bank = load_non_verbal_bank(data_path)
    clean_sub = (subtype or "").strip().lower()
    clean_diff = (difficulty or "").strip().lower()

    if clean_sub and clean_sub != "all" and clean_sub not in VALID_SUBTYPES:
        raise ValueError(
            f"Unsupported subtype '{subtype}'. Choose from: {', '.join(VALID_SUBTYPES)}."
        )
    if clean_diff and clean_diff != "all" and clean_diff not in VALID_DIFFICULTIES:
        raise ValueError(
            f"Invalid difficulty '{difficulty}'. Choose from: {', '.join(VALID_DIFFICULTIES)}."
        )

    out: List[Dict[str, Any]] = []
    for q in bank["questions"]:
        q_sub = str(q.get("subtype", "")).lower()
        q_diff = str(q.get("difficulty", "")).lower()
        if clean_sub and clean_sub != "all" and q_sub != clean_sub:
            continue
        if clean_diff and clean_diff != "all" and q_diff != clean_diff:
            continue

        item: Dict[str, Any] = {
            "id": q["id"],
            "subtype": q["subtype"],
            "difficulty": q["difficulty"],
            "prompt": q["prompt"],
            "choices": list(q.get("choices", [])),
        }
        if "series_frames" in q:
            item["series_frames"] = list(q["series_frames"])
        if "prompt_figure" in q:
            item["prompt_figure"] = dict(q["prompt_figure"])
        if include_answers:
            item["correct_index"] = int(q["correct_index"])
            item["explanation"] = q["explanation"]
        out.append(item)

    return out


def check_non_verbal_answer(
    question_id: str,
    selected_index: int,
    *,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Deterministically score a single non-verbal answer and return pattern explanation."""
    bank = load_non_verbal_bank(data_path)
    by_id = {q["id"]: q for q in bank["questions"] if q.get("id")}
    clean_id = (question_id or "").strip()
    if clean_id not in by_id:
        raise ValueError(f"Unknown question_id '{question_id}'.")

    q = by_id[clean_id]
    try:
        picked = int(selected_index)
    except (TypeError, ValueError) as exc:
        raise ValueError("selected_index must be an integer option index.") from exc

    expected = int(q["correct_index"])
    choices = list(q.get("choices", []))
    correct_alt = choices[expected]["alt"] if 0 <= expected < len(choices) else ""

    return {
        "scored_without_ai": True,
        "question_id": clean_id,
        "subtype": q["subtype"],
        "difficulty": q["difficulty"],
        "selected_index": picked,
        "correct_index": expected,
        "correct_option_alt": correct_alt,
        "is_correct": picked == expected,
        "explanation": q["explanation"],
    }
