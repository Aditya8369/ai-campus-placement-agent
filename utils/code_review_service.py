"""
Code Review Practice Service (#2226)
====================================
Loads curated Python and Java code review diffs containing planted issues
(bug, security, style, performance), hides planted explanations prior to
submission, and scores student-listed issues with partial credit before
revealing full explanations.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DATA_FILE_PATH = Path(__file__).resolve().parent.parent / "data" / "code_review_diffs.json"
VALID_LANGUAGES = ("python", "java")
VALID_DIFFICULTIES = ("easy", "medium", "hard")
VALID_CATEGORIES = ("bug", "security", "style", "performance")

_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "line",
        "code",
        "when",
        "used",
        "using",
        "does",
        "not",
        "are",
        "can",
        "will",
        "use",
    }
)


class CodeReviewPracticeError(ValueError):
    """Raised when the dataset or code review submission is invalid."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_code_review_dataset(data_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Load and validate curated Python/Java diffs from JSON."""
    target = Path(data_path) if data_path else DATA_FILE_PATH
    if not target.is_file():
        raise CodeReviewPracticeError(f"Code review diffs file not found: {target}", status_code=500)

    raw = json.loads(target.read_text(encoding="utf-8"))
    diffs = raw.get("diffs") if isinstance(raw, dict) else None
    if not isinstance(diffs, list) or len(diffs) < 15:
        count = len(diffs) if isinstance(diffs, list) else 0
        raise CodeReviewPracticeError(
            f"Code review dataset must contain at least 15 diffs, found {count}.",
            status_code=500,
        )

    for diff in diffs:
        if diff.get("language") not in VALID_LANGUAGES:
            raise CodeReviewPracticeError(
                f"Invalid language {diff.get('language')!r} in diff {diff.get('id')!r}.",
                status_code=500,
            )
        if not diff.get("diff_lines"):
            raise CodeReviewPracticeError(f"Diff {diff.get('id')!r} missing diff_lines.", status_code=500)
        issues = diff.get("planted_issues") or []
        if not issues:
            raise CodeReviewPracticeError(f"Diff {diff.get('id')!r} missing planted_issues.", status_code=500)
        for iss in issues:
            if iss.get("category") not in VALID_CATEGORIES:
                raise CodeReviewPracticeError(
                    f"Invalid category {iss.get('category')!r} in diff {diff.get('id')!r}.",
                    status_code=500,
                )
            if not iss.get("explanation") or not iss.get("keywords"):
                raise CodeReviewPracticeError(
                    f"Issue {iss.get('id')!r} must include explanation and keywords.",
                    status_code=500,
                )

    return copy.deepcopy(diffs)


def _strip_answers_for_student(diff: Dict[str, Any]) -> Dict[str, Any]:
    """Strip planted issues, keywords, and explanations prior to submission."""
    return {
        "id": diff["id"],
        "title": diff["title"],
        "language": diff["language"],
        "difficulty": diff["difficulty"],
        "file_path": diff["file_path"],
        "context": diff.get("context", ""),
        "diff_lines": copy.deepcopy(diff["diff_lines"]),
        "expected_issue_count": len(diff.get("planted_issues") or []),
    }


def list_diffs_for_student(
    *,
    language: str = "all",
    difficulty: str = "all",
    category: str = "all",
    data_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Return filtered code review diffs with answers and explanations stripped."""
    diffs = load_code_review_dataset(data_path)
    lang_f = (language or "all").strip().lower()
    diff_f = (difficulty or "all").strip().lower()
    cat_f = (category or "all").strip().lower()

    visible: List[Dict[str, Any]] = []
    for item in diffs:
        if lang_f != "all" and item["language"].lower() != lang_f:
            continue
        if diff_f != "all" and item["difficulty"].lower() != diff_f:
            continue
        if cat_f != "all":
            cats = {iss["category"].lower() for iss in item.get("planted_issues") or []}
            if cat_f not in cats:
                continue
        visible.append(_strip_answers_for_student(item))

    return visible


def _find_diff(diff_id: str, data_path: Optional[Path] = None) -> Dict[str, Any]:
    target = str(diff_id or "").strip().lower()
    for diff in load_code_review_dataset(data_path):
        if str(diff.get("id", "")).strip().lower() == target:
            return diff
    raise CodeReviewPracticeError(f"Unknown diff_id: {diff_id!r}", status_code=404)


def _normalize_review_items(submitted_issues: Any) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    if isinstance(submitted_issues, str):
        for line in submitted_issues.splitlines():
            clean = line.strip().lstrip("-*• ").strip()
            if clean:
                items.append({"text": clean, "category": ""})
    elif isinstance(submitted_issues, list):
        for entry in submitted_issues:
            if isinstance(entry, dict):
                txt = str(entry.get("text") or entry.get("comment") or "").strip()
                cat = str(entry.get("category") or "").strip().lower()
                if txt:
                    items.append({"text": txt, "category": cat if cat in VALID_CATEGORIES else ""})
            else:
                txt = str(entry or "").strip()
                if txt:
                    items.append({"text": txt, "category": ""})

    if not items:
        raise CodeReviewPracticeError("Please list at least one code review issue before submitting.")
    return items


def _tokenize_content(text: str) -> set[str]:
    tokens = {t for t in re.findall(r"[a-z0-9_+.*=-]+", text.lower()) if len(t) >= 3}
    return tokens - _STOPWORDS


def _evaluate_candidate_match(
    planted: Dict[str, Any],
    candidate: Dict[str, str],
) -> Tuple[float, str]:
    text_lower = candidate["text"].lower()
    text_tokens = _tokenize_content(text_lower)
    keywords = [str(kw).lower() for kw in (planted.get("keywords") or [])]

    kw_hits = [kw for kw in keywords if kw in text_lower]
    title_tokens = _tokenize_content(planted.get("title", ""))
    shared_title_tokens = text_tokens & title_tokens

    planted_cat = str(planted.get("category") or "").lower()
    cat_matched = (candidate.get("category") == planted_cat) or bool(
        re.search(rf"\b{re.escape(planted_cat)}\b", text_lower)
    )
    line_nums = re.findall(r"\d+", str(planted.get("line_hint") or ""))
    line_matched = any(re.search(rf"\bline\s*{ln}\b|\b{ln}\b", text_lower) for ln in line_nums)

    # Strong match (1.0): specific keyword hit or strong multi-token semantic overlap
    if len(kw_hits) >= 2 or any(" " in kw or "." in kw or "(" in kw or "==" in kw for kw in kw_hits):
        return 1.0, "matched"
    if len(kw_hits) == 1 and (len(shared_title_tokens) >= 1 or cat_matched or line_matched or len(kw_hits[0]) >= 6):
        return 1.0, "matched"
    if len(shared_title_tokens) >= 2 and (cat_matched or line_matched or len(shared_title_tokens) >= 3):
        return 1.0, "matched"

    # Partial credit (0.5): right category or partial clue/line hit without specific root cause
    if len(kw_hits) == 1 or len(shared_title_tokens) >= 1 or (cat_matched and (line_matched or len(text_tokens) >= 2)):
        return 0.5, "partial"

    return 0.0, "missed"


def score_code_review_submission(
    diff_id: str,
    submitted_issues: Any,
    *,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Match student-listed review comments against planted issues with partial credit
    and reveal full explanations post-submission.
    """
    diff = _find_diff(diff_id, data_path=data_path)
    entries = _normalize_review_items(submitted_issues)
    planted_list = diff.get("planted_issues") or []

    # One submitted item should not trivially double-score unless it contains distinct keywords,
    # so we evaluate each planted issue against the best-scoring submitted item.
    issue_results: List[Dict[str, Any]] = []
    earned_points = 0.0
    matched_count = 0
    partial_count = 0
    missed_count = 0

    for planted in planted_list:
        best_points = 0.0
        best_status = "missed"
        best_comment: Optional[str] = None

        for item in entries:
            pts, status = _evaluate_candidate_match(planted, item)
            if pts > best_points:
                best_points = pts
                best_status = status
                best_comment = item["text"]

        earned_points += best_points
        if best_status == "matched":
            matched_count += 1
        elif best_status == "partial":
            partial_count += 1
        else:
            missed_count += 1

        issue_results.append(
            {
                "id": planted["id"],
                "title": planted["title"],
                "category": planted["category"],
                "line_hint": planted.get("line_hint", ""),
                "status": best_status,
                "points_earned": best_points,
                "matched_by": best_comment,
                "explanation": planted["explanation"],
            }
        )

    max_points = float(len(planted_list))
    score_pct = round((earned_points / max_points) * 100.0, 1) if max_points > 0 else 0.0

    return {
        "diff_id": diff["id"],
        "title": diff["title"],
        "language": diff["language"],
        "submitted_count": len(entries),
        "total_planted_issues": len(planted_list),
        "matched_count": matched_count,
        "partial_count": partial_count,
        "missed_count": missed_count,
        "earned_points": earned_points,
        "max_points": max_points,
        "score_pct": score_pct,
        "issue_results": issue_results,
    }
