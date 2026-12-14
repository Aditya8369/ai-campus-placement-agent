import json
import os
import random
from typing import Any, Dict, List, Optional

DEFAULT_QUIZ_LENGTH = 5


class GlossaryQuizError(Exception):
    """Raised when glossary filter or quiz submission inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_glossary_dataset(dataset_path: Optional[str] = None) -> Dict[str, Any]:
    path = dataset_path or os.path.join("data", "placement_glossary.json")
    if not os.path.exists(path):
        raise GlossaryQuizError(f"Glossary dataset not found at '{path}'.", status_code=500)
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def search_glossary_terms(
    category: str = "all",
    search_query: str = "",
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Filters curated technical and campus-hiring glossary entries by category
    and case-insensitive substring match across acronym, full name, definition,
    and interview example.
    """
    dataset = load_glossary_dataset(dataset_path)
    categories: Dict[str, str] = dataset.get("categories", {})
    all_terms: List[Dict[str, Any]] = dataset.get("terms", [])

    clean_cat = (category or "all").strip().lower()
    if clean_cat != "all" and clean_cat not in categories:
        raise GlossaryQuizError(
            f"Unsupported category '{category}'. Valid options: all, {', '.join(categories.keys())}."
        )

    q = (search_query or "").strip().lower()
    filtered: List[Dict[str, Any]] = []

    for term in all_terms:
        if clean_cat != "all" and term.get("category") != clean_cat:
            continue

        if q:
            haystack = " ".join(
                [
                    term.get("acronym") or "",
                    term.get("full_name") or "",
                    term.get("definition") or "",
                    term.get("interview_example") or "",
                ]
            ).lower()
            if q not in haystack:
                continue

        filtered.append(
            {
                "id": term["id"],
                "acronym": term["acronym"],
                "full_name": term["full_name"],
                "category": term["category"],
                "category_label": categories.get(term["category"], term["category"]),
                "definition": term["definition"],
                "interview_example": term.get("interview_example", ""),
            }
        )

    return {
        "category": clean_cat,
        "query": search_query,
        "categories": categories,
        "total_terms": len(all_terms),
        "matched_count": len(filtered),
        "terms": filtered,
    }


def get_glossary_tooltip_entries(dataset_path: Optional[str] = None) -> List[Dict[str, str]]:
    """Return lightweight term entries from placement_glossary.json for UI tooltips."""
    dataset = load_glossary_dataset(dataset_path)
    entries: List[Dict[str, str]] = []
    for term in dataset.get("terms") or []:
        acronym = str(term.get("acronym") or "").strip()
        full_name = str(term.get("full_name") or "").strip()
        definition = str(term.get("definition") or "").strip()
        if acronym and definition:
            entries.append({
                "acronym": acronym,
                "full_name": full_name,
                "definition": definition,
            })
    entries.sort(key=lambda item: len(item["acronym"]), reverse=True)
    return entries


def generate_quick_check_quiz(
    num_questions: int = DEFAULT_QUIZ_LENGTH,
    category: str = "all",
    seed: Optional[int] = None,
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generates a 5-question multiple-choice quick-check drill from the glossary
    dataset. Each question presents 4 distinct options (1 accurate definition +
    3 plausible distractors) and preserves canonical `term_id` so grading is
    stateless and deterministic.
    """
    dataset = load_glossary_dataset(dataset_path)
    categories: Dict[str, str] = dataset.get("categories", {})
    all_terms: List[Dict[str, Any]] = dataset.get("terms", [])

    clean_cat = (category or "all").strip().lower()
    if clean_cat != "all" and clean_cat not in categories:
        raise GlossaryQuizError(f"Unsupported quiz category '{category}'.")

    pool = [
        t for t in all_terms if clean_cat == "all" or t.get("category") == clean_cat
    ]
    if len(pool) < 4:
        pool = list(all_terms)

    rng = random.Random(seed)
    count = max(1, min(int(num_questions), len(pool)))
    selected_terms = rng.sample(pool, count)

    questions: List[Dict[str, Any]] = []
    for idx, term in enumerate(selected_terms, start=1):
        correct_def = term["definition"].strip()
        distractors = [
            d.strip()
            for d in (term.get("distractor_definitions") or [])
            if d and d.strip() != correct_def
        ]

        # Backfill from other glossary definitions if fewer than 3 custom distractors exist
        if len(distractors) < 3:
            other_defs = [
                other["definition"].strip()
                for other in all_terms
                if other["id"] != term["id"] and other["definition"].strip() not in distractors
            ]
            rng.shuffle(other_defs)
            distractors.extend(other_defs[: 3 - len(distractors)])

        options_text = [correct_def] + distractors[:3]
        rng.shuffle(options_text)

        options = [
            {"option_id": chr(65 + opt_idx), "text": opt_txt}
            for opt_idx, opt_txt in enumerate(options_text)
        ]

        questions.append(
            {
                "question_number": idx,
                "term_id": term["id"],
                "acronym": term["acronym"],
                "full_name": term["full_name"],
                "category_label": categories.get(term["category"], term["category"]),
                "prompt": f"What does {term['acronym']} ({term['full_name']}) refer to?",
                "options": options,
            }
        )

    return {
        "category": clean_cat,
        "question_count": len(questions),
        "questions": questions,
    }


def grade_quick_check_quiz(
    submissions: List[Dict[str, Any]],
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Grades a student's 5-question multiple-choice drill submission against the
    canonical glossary dataset and returns immediate score feedback plus full
    explanations and interview examples for every question.
    """
    if not isinstance(submissions, list) or len(submissions) == 0:
        raise GlossaryQuizError("Please answer at least one quiz question before submitting.")

    dataset = load_glossary_dataset(dataset_path)
    terms_by_id: Dict[str, Dict[str, Any]] = {
        t["id"]: t for t in dataset.get("terms", [])
    }

    graded_items: List[Dict[str, Any]] = []
    correct_count = 0

    for idx, entry in enumerate(submissions, start=1):
        if not isinstance(entry, dict):
            raise GlossaryQuizError(f"Submission item #{idx} must be an object.")

        term_id = str(entry.get("term_id") or "").strip()
        selected_text = str(entry.get("selected_text") or "").strip()

        term = terms_by_id.get(term_id)
        if not term:
            raise GlossaryQuizError(f"Unknown glossary term ID '{term_id}' in quiz submission.")

        canonical_answer = term["definition"].strip()
        is_correct = bool(selected_text) and (selected_text == canonical_answer)
        if is_correct:
            correct_count += 1

        graded_items.append(
            {
                "question_number": idx,
                "term_id": term_id,
                "acronym": term["acronym"],
                "full_name": term["full_name"],
                "selected_text": selected_text or "(Unanswered)",
                "correct_answer": canonical_answer,
                "is_correct": is_correct,
                "explanation": (
                    f"{term['acronym']} stands for {term['full_name']}. {canonical_answer} "
                    f"Interview context: {term.get('interview_example', '')}"
                ).strip(),
            }
        )

    total_questions = len(graded_items)
    score_pct = round((correct_count / total_questions) * 100.0, 1)

    if score_pct >= 80.0:
        feedback_banner = "Strong Recall! You are ready for rapid-fire technical & HR terminology checks."
    elif score_pct >= 60.0:
        feedback_banner = "Good Progress — review the highlighted explanations below to lock in the missed terms."
    else:
        feedback_banner = "Review Recommended — read the explanations below and retake a fresh 5-question drill."

    return {
        "score": correct_count,
        "total": total_questions,
        "score_pct": score_pct,
        "feedback_banner": feedback_banner,
        "results": graded_items,
    }
