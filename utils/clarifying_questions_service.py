"""
Clarifying Questions Drill Service (#1938).

Loads intentionally ambiguous interview prompts from data/clarifying_problems.json,
withholds model questions prior to submission, and scores how many key
ambiguities (inputs, constraints, edge cases, expected output) the student covered.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Union


CLARIFYING_PROBLEMS_PATH = Path(__file__).resolve().parents[1] / "data" / "clarifying_problems.json"

DIMENSION_LABELS: Dict[str, str] = {
    "inputs": "Inputs & Semantics",
    "constraints": "Scale & Constraints",
    "edge_cases": "Edge Cases",
    "expected_output": "Expected Output",
}


class ClarifyingProblemsDataError(ValueError):
    """Raised when clarifying_problems.json is missing or malformed."""


def load_clarifying_problems(data_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Load and validate intentionally ambiguous problems from JSON."""
    target = Path(data_path) if data_path else CLARIFYING_PROBLEMS_PATH
    if not target.exists():
        raise ClarifyingProblemsDataError(f"Clarifying problems file not found: {target}")

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ClarifyingProblemsDataError(f"Invalid JSON in {target}: {exc}") from exc

    problems = payload.get("problems") if isinstance(payload, dict) else None
    if not isinstance(problems, list) or not problems:
        raise ClarifyingProblemsDataError("Data file must contain a non-empty 'problems' list.")

    seen_ids = set()
    for p in problems:
        if not isinstance(p, dict):
            raise ClarifyingProblemsDataError("Each problem entry must be an object.")
        pid = str(p.get("id") or "").strip()
        if not pid or pid in seen_ids:
            raise ClarifyingProblemsDataError(f"Missing or duplicate problem id: {pid!r}")
        seen_ids.add(pid)
        for req in ("title", "ambiguous_prompt", "ambiguities"):
            if not p.get(req):
                raise ClarifyingProblemsDataError(f"Problem {pid!r} missing required field {req!r}")
    return problems


def get_public_problems_list(data_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Return problem statements WITHOUT revealing model clarifying questions before submit."""
    problems = load_clarifying_problems(data_path=data_path)
    safe_list: List[Dict[str, Any]] = []
    for p in problems:
        ambiguities = p.get("ambiguities") or []
        safe_list.append(
            {
                "id": p["id"],
                "title": p["title"],
                "category": p.get("category", "General"),
                "difficulty": p.get("difficulty", "Intermediate"),
                "ambiguous_prompt": p["ambiguous_prompt"],
                "ambiguity_count": len(ambiguities),
                "dimensions": [
                    DIMENSION_LABELS.get(a.get("dimension", ""), a.get("dimension", ""))
                    for a in ambiguities
                ],
            }
        )
    return safe_list


def parse_submitted_questions(raw_input: Union[str, Iterable[str], None]) -> List[str]:
    """Normalize multiline string or iterable into clean non-empty student questions."""
    if raw_input is None:
        return []
    if isinstance(raw_input, str):
        lines = raw_input.splitlines()
    elif isinstance(raw_input, Iterable):
        lines = [str(x) for x in raw_input]
    else:
        return []

    cleaned: List[str] = []
    for line in lines:
        item = re.sub(r"^\s*(?:\d+[.)]|[-*\u2022]+)\s*", "", line).strip()
        if len(item) >= 3:
            cleaned.append(item)
    return cleaned


def _score_question_against_ambiguity(question_text: str, ambiguity: Dict[str, Any]) -> int:
    """Return keyword/token match score between a student question and an ambiguity item."""
    q_lower = question_text.lower()
    tokens = set(re.findall(r"[a-z0-9_+.-]+", q_lower))
    score = 0
    for kw in ambiguity.get("keywords") or []:
        kw_l = str(kw).strip().lower()
        if not kw_l:
            continue
        if " " in kw_l or "-" in kw_l:
            if kw_l in q_lower:
                score += 2
        elif kw_l in tokens or (len(kw_l) >= 4 and any(t.startswith(kw_l) or kw_l in t for t in tokens)):
            score += 1
    return score


def evaluate_clarifying_questions(
    problem_id: str,
    submitted_questions: Union[str, Iterable[str], None],
    *,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Evaluate submitted clarifying questions and reveal covered/missed & model list afterwards."""
    problems = load_clarifying_problems(data_path=data_path)
    by_id = {p["id"]: p for p in problems}
    problem = by_id.get((problem_id or "").strip())
    if not problem:
        raise KeyError(f"Unknown clarifying-questions problem_id: {problem_id!r}")

    student_qs = parse_submitted_questions(submitted_questions)
    if not student_qs:
        raise ValueError("Please submit at least one clarifying question before viewing feedback.")

    ambiguities = problem.get("ambiguities") or []
    covered: List[Dict[str, Any]] = []
    missed: List[Dict[str, Any]] = []
    model_questions: List[Dict[str, Any]] = []

    for amb in ambiguities:
        best_q = None
        best_score = 0
        for sq in student_qs:
            sc = _score_question_against_ambiguity(sq, amb)
            if sc > best_score:
                best_score = sc
                best_q = sq

        dim = amb.get("dimension", "inputs")
        entry = {
            "id": amb["id"],
            "dimension": dim,
            "dimension_label": DIMENSION_LABELS.get(dim, dim.title()),
            "label": amb["label"],
            "model_question": amb["model_question"],
            "why_it_matters": amb.get("why_it_matters", ""),
        }
        model_questions.append(entry)

        if best_score >= 1 and best_q is not None:
            covered.append({**entry, "matched_student_question": best_q})
        else:
            missed.append(entry)

    total = len(ambiguities)
    covered_count = len(covered)
    score_pct = round((covered_count / total) * 100.0, 1) if total else 0.0

    return {
        "problem_id": problem["id"],
        "problem_title": problem["title"],
        "ambiguous_prompt": problem["ambiguous_prompt"],
        "submitted_questions": student_qs,
        "covered_count": covered_count,
        "missed_count": len(missed),
        "total_ambiguities": total,
        "score_pct": score_pct,
        "covered": covered,
        "missed": missed,
        "model_questions": model_questions,
    }
