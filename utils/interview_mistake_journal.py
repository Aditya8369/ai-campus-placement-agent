"""
Technical Interview Mistake Journal (utils/interview_mistake_journal.py)
========================================================================
Enables students to log and categorize mistakes encountered during technical
and mock interviews (logic errors, syntax, time management, unclear explanation,
missing edge cases, brute-force suboptimal approach), producing automated pattern
analytics and actionable revision lists (Issue #816).
"""

from datetime import datetime, timezone
import uuid
from typing import Dict, Any, List, Optional

VALID_MISTAKE_CATEGORIES = {
    "logic_error": "Logic or algorithmic flaw",
    "syntax_error": "Language syntax or API misunderstanding",
    "time_management": "Ran out of time or spent too long on planning",
    "unclear_explanation": "Poor communication or failing to explain thought process",
    "missing_edge_cases": "Overlooked empty/null, single-item, or boundary inputs",
    "suboptimal_complexity": "Produced brute-force solution without optimization",
}

# In-memory journal store: _MISTAKE_STORE[student_id] = [ entries ]
_MISTAKE_STORE: Dict[str, List[Dict[str, Any]]] = {}


def log_interview_mistake(
    student_id: str,
    problem_title: str,
    category: str,
    notes: str,
    company: Optional[str] = None,
    correct_approach: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Logs an interview mistake entry for a student.
    """
    if not student_id or not problem_title or not category:
        return {"success": False, "error": "student_id, problem_title, and category are required"}

    cat_key = category.lower().replace(" ", "_")
    cat_desc = VALID_MISTAKE_CATEGORIES.get(cat_key, "Other / General Mistake")

    entry = {
        "id": f"mistake_{uuid.uuid4().hex[:8]}",
        "student_id": student_id,
        "problem_title": problem_title.strip(),
        "category": cat_key,
        "category_label": cat_desc,
        "notes": notes.strip() if notes else "",
        "company": company.strip() if company else "General Practice",
        "correct_approach": correct_approach.strip() if correct_approach else "",
        "logged_at": datetime.now(timezone.utc).isoformat(),
        "revised": False,
    }

    if student_id not in _MISTAKE_STORE:
        _MISTAKE_STORE[student_id] = []

    _MISTAKE_STORE[student_id].append(entry)

    return {
        "success": True,
        "message": "Mistake logged to technical journal",
        "entry": entry,
    }


def get_mistake_patterns_and_revision(
    student_id: str,
) -> Dict[str, Any]:
    """
    Analyzes logged mistakes to generate category distributions, pattern insights,
    and a prioritized revision list.
    """
    entries = _MISTAKE_STORE.get(student_id, [])

    if not entries:
        return {
            "success": True,
            "total_mistakes": 0,
            "category_distribution": {},
            "top_recurring_pattern": None,
            "revision_list": [],
            "recommendation": "No mistakes logged yet. Practice a mock technical session to start journaling.",
        }

    distribution: Dict[str, int] = {}
    for e in entries:
        cat = e["category"]
        distribution[cat] = distribution.get(cat, 0) + 1

    sorted_patterns = sorted(distribution.items(), key=lambda x: x[1], reverse=True)
    top_cat, top_count = sorted_patterns[0]
    top_cat_label = VALID_MISTAKE_CATEGORIES.get(top_cat, top_cat.title())

    # Build revision recommendations
    tips = {
        "logic_error": "Dedicate time to dry-run algorithms on paper with trace tables before typing.",
        "syntax_error": "Practice language standard library APIs and common data structures daily.",
        "time_management": "Use 5-min bounding: 5 mins understanding & examples, 15 mins coding, 5 mins testing.",
        "unclear_explanation": "Practice out-loud mock interviews using the REACT (Repeat, Example, Approach, Code, Test) method.",
        "missing_edge_cases": "Always test 3 canonical cases first: empty/null, minimum size, and duplicates/overflow.",
        "suboptimal_complexity": "State time/space complexity before coding and evaluate hash maps / two-pointers before brute-force.",
    }

    unrevised = [e for e in entries if not e.get("revised")]

    return {
        "success": True,
        "total_mistakes": len(entries),
        "unrevised_count": len(unrevised),
        "category_distribution": distribution,
        "top_recurring_pattern": {
            "category": top_cat,
            "label": top_cat_label,
            "count": top_count,
            "percentage": round((top_count / len(entries)) * 100, 1),
            "tailored_advice": tips.get(top_cat, "Focus revision on this category."),
        },
        "revision_list": unrevised[:10],
    }


def mark_mistake_revised(
    student_id: str,
    mistake_id: str,
) -> Dict[str, Any]:
    """
    Marks a mistake as revised once student masters the solution.
    """
    entries = _MISTAKE_STORE.get(student_id, [])
    for e in entries:
        if e["id"] == mistake_id:
            e["revised"] = True
            return {"success": True, "message": "Mistake marked as revised"}
    return {"success": False, "error": "Mistake entry not found"}
