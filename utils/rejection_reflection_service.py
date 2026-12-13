"""
Rejection Reflection & Support Service (utils/rejection_reflection_service.py)
==============================================================================
Provides purely local, privacy-preserving reflection recommendations and loads
campus counselling & support contacts from data/campus_support_contacts.json.
No reflection text is ever sent to any external service or AI API.
"""

import json
import os
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SUPPORT_CONFIG_PATH = os.path.join(BASE_DIR, "data", "campus_support_contacts.json")

DEFAULT_DISCLAIMER = (
    "This app is a placement preparation tool and is not a substitute for "
    "professional counselling, mental health care, or medical support."
)

PRACTICE_RULES: List[Dict[str, Any]] = [
    {
        "keywords": ("dsa", "coding", "algorithm", "array", "tree", "graph", "dp", "leetcode", "oa", "code"),
        "title": "DSA & Coding Practice",
        "url": "/coding-practice",
        "reason": "Practice structured coding problems and output prediction at your own pace.",
    },
    {
        "keywords": ("aptitude", "quant", "logical", "math", "speed", "test", "mcq", "reasoning"),
        "title": "Aptitude Practice",
        "url": "/aptitude",
        "reason": "Build speed and accuracy on timed quantitative and logical reasoning tests.",
    },
    {
        "keywords": ("hr", "behavioral", "behavioural", "communication", "intro", "confidence", "nervous", "story"),
        "title": "HR Answer Bank",
        "url": "/interview/hr-answer-bank",
        "reason": "Refine calm, structured answers for common HR and behavioral questions.",
    },
    {
        "keywords": ("interview", "technical", "system design", "sql", "oops", "os", "dbms", "question"),
        "title": "Interview Question Practice",
        "url": "/interview/bookmarks",
        "reason": "Review bookmarked technical and behavioral interview questions.",
    },
    {
        "keywords": ("flashcard", "revise", "revision", "forget", "memory", "recall"),
        "title": "Spaced-Repetition Flashcards",
        "url": "/interview/flashcards",
        "reason": "Reinforce key concepts in short, low-stress daily sessions.",
    },
    {
        "keywords": ("resume", "cv", "ats", "project", "shortlist", "formatting", "bullets"),
        "title": "Resume & ATS Workspace",
        "url": "/",
        "reason": "Check role alignment and strengthen project bullets before your next application.",
    },
]


def load_support_contacts(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load campus counselling and support contacts from the JSON config file."""
    target_path = config_path or DEFAULT_SUPPORT_CONFIG_PATH
    with open(target_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    contacts = payload.get("contacts") or []
    disclaimer = str(payload.get("disclaimer") or DEFAULT_DISCLAIMER).strip()
    return {
        "disclaimer": disclaimer,
        "contacts": contacts,
    }


def recommend_practice_links(
    went_well: str = "",
    to_improve: str = "",
    next_step: str = "",
) -> List[Dict[str, str]]:
    """
    Match reflection text locally against PRACTICE_RULES without sending
    any reflection text to an external service.
    """
    combined = f"{went_well} {to_improve} {next_step}".lower()
    matched: List[Dict[str, str]] = []
    seen_urls = set()

    for rule in PRACTICE_RULES:
        if any(kw in combined for kw in rule["keywords"]):
            if rule["url"] not in seen_urls:
                seen_urls.add(rule["url"])
                matched.append({
                    "title": rule["title"],
                    "url": rule["url"],
                    "reason": rule["reason"],
                })

    if not matched:
        # Helpful default practice links when no specific keywords matched
        for rule in PRACTICE_RULES[:2]:
            matched.append({
                "title": rule["title"],
                "url": rule["url"],
                "reason": rule["reason"],
            })

    return matched[:4]
