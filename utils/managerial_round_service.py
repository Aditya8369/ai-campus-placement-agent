"""
Curated Managerial Round Interview Service (#2221).

Provides 25+ curated hiring-manager questions focused on Ownership,
Prioritisation, Deadlines, and Conflict, along with manager expectations
("What Managers Look For"), short answer outlines, outline criteria, and
criteria-grounded answer evaluation helpers.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

ROUND_MANAGERIAL = "Managerial"

MANAGERIAL_QUESTIONS_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "managerial_interview_questions.json"
)

THEME_ORDER = ("ownership", "prioritisation", "deadlines", "conflict")

THEME_LABELS: Dict[str, str] = {
    "ownership": "Ownership & Accountability",
    "prioritisation": "Prioritisation & Trade-offs",
    "deadlines": "Deadlines & Delivery",
    "conflict": "Conflict & Stakeholder Alignment",
}

VALID_DIFFICULTIES = {"Beginner", "Intermediate", "Advanced"}


class ManagerialRoundError(ValueError):
    """Raised when curated managerial interview dataset fails schema validation."""


@lru_cache(maxsize=4)
def _cached_load_managerial_questions(resolved_path: str) -> Dict[str, Any]:
    target = Path(resolved_path)
    if not target.exists():
        raise ManagerialRoundError(f"Managerial interview question bank not found: {target}")

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ManagerialRoundError(f"Invalid JSON in {target}: {exc}") from exc

    questions = payload.get("questions") if isinstance(payload, dict) else None
    if not isinstance(questions, list) or len(questions) < 25:
        raise ManagerialRoundError(
            "Curated managerial question bank must contain at least 25 questions."
        )

    seen_ids = set()
    for item in questions:
        if not isinstance(item, dict):
            raise ManagerialRoundError("Each managerial question entry must be an object.")
        qid = str(item.get("id") or "").strip()
        if not qid or qid in seen_ids:
            raise ManagerialRoundError(f"Missing or duplicate managerial question id: {qid!r}")
        seen_ids.add(qid)
        for req in ("theme", "theme_label", "difficulty", "question", "what_managers_look_for"):
            if not str(item.get(req) or "").strip():
                raise ManagerialRoundError(f"Question {qid!r} missing required field {req!r}")
        if item["theme"] not in THEME_LABELS:
            raise ManagerialRoundError(f"Question {qid!r} has unknown theme {item['theme']!r}")
        if item["difficulty"] not in VALID_DIFFICULTIES:
            raise ManagerialRoundError(
                f"Question {qid!r} has invalid difficulty {item['difficulty']!r}"
            )
        outline = item.get("answer_outline")
        criteria = item.get("outline_criteria")
        if not isinstance(outline, list) or len(outline) < 2:
            raise ManagerialRoundError(
                f"Question {qid!r} must include a short answer_outline with at least 2 points."
            )
        if not isinstance(criteria, list) or len(criteria) < 2:
            raise ManagerialRoundError(
                f"Question {qid!r} must define outline_criteria for feedback evaluation."
            )

    return payload


def load_managerial_questions(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Loads and validates curated Managerial round questions from JSON."""
    target = str((Path(data_path) if data_path else MANAGERIAL_QUESTIONS_PATH).resolve())
    return _cached_load_managerial_questions(target)


def reload_managerial_questions_cache() -> None:
    """Clears the cached managerial question bank for hot-reload workflows."""
    _cached_load_managerial_questions.cache_clear()


def normalize_managerial_theme(raw_theme: Optional[str]) -> str:
    """Normalizes optional theme filter parameter for Managerial round."""
    val = (raw_theme or "").strip().lower().replace("-", "_").replace("prioritization", "prioritisation")
    return val if val in THEME_LABELS else ""


def filter_managerial_questions(
    *,
    theme: Optional[str] = None,
    difficulty: Optional[str] = None,
    data_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Returns curated managerial questions filtered optionally by theme and difficulty."""
    payload = load_managerial_questions(data_path=data_path)
    norm_theme = normalize_managerial_theme(theme)
    norm_diff = (difficulty or "").strip().capitalize()
    if norm_diff not in VALID_DIFFICULTIES:
        norm_diff = ""

    return [
        dict(q)
        for q in payload["questions"]
        if (not norm_theme or q["theme"] == norm_theme)
        and (not norm_diff or q["difficulty"] == norm_diff)
    ]


def build_managerial_session_questions(
    *,
    difficulty: str = "Intermediate",
    theme: Optional[str] = None,
    count: int = 5,
    data_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """
    Assembles a focused Managerial mock interview session (default 5 questions)
    balanced across Ownership, Prioritisation, Deadlines, and Conflict.
    """
    payload = load_managerial_questions(data_path=data_path)
    all_questions = [dict(q) for q in payload["questions"]]
    norm_diff = (difficulty or "Intermediate").strip().capitalize()
    if norm_diff not in VALID_DIFFICULTIES:
        norm_diff = "Intermediate"
    norm_theme = normalize_managerial_theme(theme)
    target_count = max(1, min(15, int(count or 5)))

    if norm_theme:
        pool = [q for q in all_questions if q["theme"] == norm_theme]
    else:
        pool = all_questions

    preferred = [q for q in pool if q["difficulty"] == norm_diff]
    fallback = [q for q in pool if q["difficulty"] != norm_diff]
    ordered_pool = preferred + fallback

    selected: List[Dict[str, Any]] = []
    seen_ids = set()

    if not norm_theme:
        # Cover each core managerial theme before adding additional prompts
        for th in THEME_ORDER:
            if len(selected) >= target_count:
                break
            match = next((q for q in ordered_pool if q["theme"] == th and q["id"] not in seen_ids), None)
            if match:
                seen_ids.add(match["id"])
                selected.append(match)

    for cand in ordered_pool:
        if len(selected) >= target_count:
            break
        if cand["id"] not in seen_ids:
            seen_ids.add(cand["id"])
            selected.append(cand)

    session_questions: List[Dict[str, Any]] = []
    for idx, q in enumerate(selected):
        session_questions.append(
            {
                "index": idx,
                "id": q["id"],
                "type": ROUND_MANAGERIAL,
                "question": q["question"],
                "difficulty": q["difficulty"],
                "is_behavioral": True,
                "theme": q["theme"],
                "theme_label": q["theme_label"],
                "what_managers_look_for": q["what_managers_look_for"],
                "answer_outline": list(q["answer_outline"]),
                "outline_criteria": list(q["outline_criteria"]),
            }
        )
    return session_questions


def get_managerial_round_summary(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Returns summary counts and theme guidance for UI selectors and API consumers."""
    payload = load_managerial_questions(data_path=data_path)
    questions = payload["questions"]
    theme_counts = Counter(q["theme"] for q in questions)
    diff_counts = Counter(q["difficulty"] for q in questions)
    themes_meta = payload.get("themes") or [
        {"id": th, "label": THEME_LABELS[th], "what_managers_look_for": ""}
        for th in THEME_ORDER
    ]
    return {
        "round": ROUND_MANAGERIAL,
        "total_questions": len(questions),
        "themes": [
            {
                "id": t["id"],
                "label": t["label"],
                "what_managers_look_for": t.get("what_managers_look_for", ""),
                "count": theme_counts.get(t["id"], 0),
            }
            for t in themes_meta
        ],
        "difficulties": dict(diff_counts),
    }


def lookup_managerial_question_by_text(
    question_text: str, data_path: Optional[Path] = None
) -> Optional[Dict[str, Any]]:
    """Finds a curated managerial question entry matching `question_text`."""
    clean = str(question_text or "").strip().lower()
    if not clean:
        return None
    payload = load_managerial_questions(data_path=data_path)
    for q in payload["questions"]:
        if str(q.get("question") or "").strip().lower() == clean:
            return dict(q)
    return None


def _criterion_matched(text_lower: str, item: Dict[str, Any]) -> bool:
    keywords = item.get("keywords") or []
    for kw in keywords:
        kw_clean = str(kw or "").strip().lower()
        if not kw_clean:
            continue
        if " " in kw_clean:
            if kw_clean in text_lower:
                return True
        else:
            if re.search(rf"\b{re.escape(kw_clean)}", text_lower):
                return True

    # Fallback check against significant tokens from the criterion name itself
    crit_tokens = [
        tok
        for tok in re.findall(r"[a-z]{4,}", str(item.get("criterion") or "").lower())
        if tok not in {"with", "from", "that", "this", "plan"}
    ]
    return any(tok in text_lower for tok in crit_tokens)


def evaluate_answer_against_outline(
    question_obj: Optional[Dict[str, Any]],
    answer_text: str,
    simple_english: bool = False,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Evaluates a candidate's Managerial response against the question's curated
    outline criteria, returning per-criterion coverage and explicit criterion feedback.
    """
    q_meta = dict(question_obj or {})
    if not q_meta.get("answer_outline") and q_meta.get("question"):
        matched = lookup_managerial_question_by_text(q_meta["question"], data_path=data_path)
        if matched:
            q_meta = matched

    outline_items = q_meta.get("answer_outline") or []
    if not outline_items:
        outline_items = [
            {"criterion": "Personal Ownership", "point": "State your specific actions clearly without shifting blame.", "keywords": ["i ", "owned", "responsibility", "fixed", "led"]},
            {"criterion": "Trade-off & Stakeholder Comms", "point": "Explain the reasoning, trade-offs, and who you kept updated.", "keywords": ["trade-off", "priority", "communicated", "manager", "stakeholder", "team"]},
            {"criterion": "Outcome & Prevention", "point": "Highlight the result and how you prevented recurrence.", "keywords": ["result", "impact", "metric", "prevent", "test", "improved"]},
        ]

    raw_answer = str(answer_text or "").strip()
    text_lower = raw_answer.lower()

    covered: List[str] = []
    missing: List[str] = []
    criteria_breakdown: List[Dict[str, str]] = []

    for item in outline_items:
        crit_name = str(item.get("criterion") or "Outline Point").strip()
        point_text = str(item.get("point") or "").strip()
        is_hit = bool(raw_answer) and _criterion_matched(text_lower, item)
        status = "covered" if is_hit else "missing"
        if is_hit:
            covered.append(crit_name)
        else:
            missing.append(crit_name)
        criteria_breakdown.append(
            {
                "criterion": crit_name,
                "status": status,
                "guidance": point_text,
            }
        )

    total = len(criteria_breakdown) or 1
    coverage_score = int(round((len(covered) / total) * 100))

    if not raw_answer:
        summary = (
            f"No answer submitted. Cover these outline criteria: {', '.join(missing)}."
            if simple_english
            else f"No response provided. Structure your answer around the outline criteria: {', '.join(missing)}."
        )
    elif not missing:
        summary = (
            f"Good job! Your answer covers all outline criteria ({', '.join(covered)})."
            if simple_english
            else f"Strong managerial framing: your answer addresses every outline criterion ({', '.join(covered)})."
        )
    elif covered:
        summary = (
            f"Your answer covers {', '.join(covered)}, but missed {', '.join(missing)}."
            if simple_english
            else (
                f"Outline criteria check: addressed {', '.join(covered)}; "
                f"strengthen your response by adding {', '.join(missing)}."
            )
        )
    else:
        summary = (
            f"Your answer missed key outline criteria: {', '.join(missing)}."
            if simple_english
            else (
                f"Your answer does not clearly address the outline criteria ({', '.join(missing)}). "
                "Follow the managerial outline points to demonstrate ownership and judgement."
            )
        )

    return {
        "round": ROUND_MANAGERIAL,
        "theme": q_meta.get("theme", ""),
        "theme_label": q_meta.get("theme_label", "Managerial Judgement"),
        "what_managers_look_for": q_meta.get("what_managers_look_for", ""),
        "outline_criteria": [c["criterion"] for c in criteria_breakdown],
        "covered_criteria": covered,
        "missing_criteria": missing,
        "coverage_score": coverage_score,
        "criteria_breakdown": criteria_breakdown,
        "outline_feedback_summary": summary,
    }
