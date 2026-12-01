"""
Interview Question Difficulty Calibrator (utils/question_difficulty_calibrator.py)
====================================================================================
Analyses interview questions by detecting topic complexity indicators, algorithm
requirements, system design scope, and depth of reasoning needed to assign a
calibrated difficulty level (Easy / Medium / Hard / Expert) with a rationale.
Supports batch calibration of question sets. (Issue #807)
"""

import re
from typing import Dict, Any, List, Optional

# ---------------------------------------------------------------------------
# Signal dictionaries
# ---------------------------------------------------------------------------

EASY_SIGNALS = [
    r"\bfibonacci\b", r"\bfactorial\b", r"\bpalindrome\b",
    r"\breverse\b.*\bstring\b", r"\bstring\b.*\breverse\b",
    r"\banagram\b", r"\bfizzbuzz\b", r"\bfizz.?buzz\b",
    r"\bsum\b.*\barray\b", r"\barray\b.*\bsum\b",
    r"\bcount\b.*\boccurrence", r"\boccurrence\b.*\bcount\b",
    r"\bprime\b.*\bnumber\b", r"\bnumber\b.*\bprime\b",
    r"\beven\b.*\bodd\b", r"\bswap\b.*\bvariable",
    r"\blinked list\b.*\btraversal\b", r"\bstack\b.*\bpush\b",
    r"\bhello world\b", r"\bbasic\b.*\bsort\b",
    r"\bsimple\b.*\bloop\b",
]

MEDIUM_SIGNALS = [
    r"\bbinary search\b", r"\btwo.?pointer\b",
    r"\bsliding window\b", r"\bhash.?map\b",
    r"\bbfs\b", r"\bdfs\b", r"\bgraph traversal\b",
    r"\btree\b.*\b(level|order|path)\b",
    r"\bdynamic programming\b(?!.*\badvanced\b)",
    r"\bmerge sort\b", r"\bquick sort\b", r"\bheap sort\b",
    r"\brecursion\b.*\btree\b", r"\btrie\b",
    r"\bprefix sum\b", r"\bmatrix\b.*\btraversal\b",
    r"\bqueue\b.*\bpriority\b", r"\bstring manipulation\b",
    r"\blru cache\b", r"\bbacktracking\b(?!.*\badvanced\b)",
    r"\bmodal.*\bdesign\b",
    r"\bclass\b.*\binheritance\b", r"\bpolymorphism\b",
]

HARD_SIGNALS = [
    r"\badvanced\b.*\bdynamic programming\b", r"\bdynamic programming\b.*\badvanced\b",
    r"\bsegment tree\b", r"\bfenwick tree\b", r"\bbinary indexed tree\b",
    r"\bgraph\b.*\bshortest path\b", r"\bshortest path\b.*\bgraph\b",
    r"\bmin.?cut\b", r"\bmax.?flow\b", r"\bnetwork flow\b",
    r"\btopological sort\b", r"\bstrongly connected\b",
    r"\bknapsack\b.*\b(variant|extended|multidimensional)\b",
    r"\badvanced backtracking\b", r"\bmemoization\b.*\bcomplex\b",
    r"\bbit manipulation\b.*\b(hard|trick|advanced)\b",
    r"\bnp.?hard\b", r"\bnp.?complete\b",
    r"\bconvex hull\b", r"\bline sweep\b",
    r"\babi\b.*\bdesign\b", r"\bapi\b.*\brate limit\b",
    r"\bdesign.*\b(twitter|youtube|uber|instagram|facebook|whatsapp)\b",
    r"\bsystem design\b.*\b(scalab|distribut|microservice|load balanc)\b",
]

EXPERT_SIGNALS = [
    r"\bdistributed\b.*\b(consensus|transaction|lock|system)\b",
    r"\braft\b.*\bconsensus\b", r"\bpaxos\b",
    r"\bcap theorem\b.*\b(design|implement)\b",
    r"\bsharding\b.*\bconsistent hashing\b",
    r"\bcompiler\b.*\b(design|implement)\b",
    r"\boperating system\b.*\b(scheduler|memory|design)\b",
    r"\bvirtual machine\b.*\bdesign\b",
    r"\bcryptograph\b.*\b(implement|design)\b",
    r"\bml\b.*\btraining\b.*\bdistributed\b",
    r"\bneural network\b.*\b(implement|scratch|train)\b",
    r"\blow.?level\b.*\b(memory|pointer|garbage collection)\b",
    r"\bkernel\b.*\b(module|driver|design)\b",
]

# Topic category patterns
TOPIC_PATTERNS: List[Dict[str, Any]] = [
    {"topic": "Arrays & Strings", "pattern": r"\b(array|string|substring|subarray|character)\b"},
    {"topic": "Linked Lists", "pattern": r"\blinked.?list\b"},
    {"topic": "Trees & Graphs", "pattern": r"\b(tree|graph|node|edge|bfs|dfs)\b"},
    {"topic": "Dynamic Programming", "pattern": r"\bdynamic programming\b|\bdp\b"},
    {"topic": "System Design", "pattern": r"\bsystem design\b|\bdesign.*system\b"},
    {"topic": "Object-Oriented Design", "pattern": r"\b(oop|object.?orient|class|inherit|polymorphi)\b"},
    {"topic": "Sorting & Searching", "pattern": r"\b(sort|search|binary search)\b"},
    {"topic": "Concurrency", "pattern": r"\b(thread|mutex|deadlock|concurrent|async|parallel)\b"},
    {"topic": "Database & SQL", "pattern": r"\b(sql|query|join|index|database|schema)\b"},
    {"topic": "Bit Manipulation", "pattern": r"\bbit.?(manipulation|shift|mask|xor)\b"},
    {"topic": "Behavioural", "pattern": r"\b(tell me|describe a time|give an example|how did you|why did you)\b"},
]

DIFFICULTY_ORDER = {"Easy": 1, "Medium": 2, "Hard": 3, "Expert": 4}
DIFFICULTY_PREP_TIME = {
    "Easy": "15–30 minutes",
    "Medium": "1–2 hours",
    "Hard": "3–5 hours",
    "Expert": "1–3 days (deep study)",
}


# ---------------------------------------------------------------------------
# Core calibration logic
# ---------------------------------------------------------------------------

def _count_signals(text: str, patterns: List[str]) -> int:
    low = text.lower()
    return sum(1 for p in patterns if re.search(p, low))


def _detect_topics(text: str) -> List[str]:
    low = text.lower()
    return [tp["topic"] for tp in TOPIC_PATTERNS if re.search(tp["pattern"], low)]


def calibrate_question_difficulty(
    question: str,
    context: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Analyses an interview question and assigns a calibrated difficulty label.

    Args:
        question: The interview question text.
        context:  Optional extra context (role, company, round type).

    Returns:
        Dict with difficulty label, score, rationale, detected topics, and
        preparation time estimate.
    """
    if not question or not question.strip():
        return {"success": False, "error": "Question text is required."}

    full_text = question + (" " + context if context else "")

    expert_hits = _count_signals(full_text, EXPERT_SIGNALS)
    hard_hits = _count_signals(full_text, HARD_SIGNALS)
    medium_hits = _count_signals(full_text, MEDIUM_SIGNALS)
    easy_hits = _count_signals(full_text, EASY_SIGNALS)
    topics = _detect_topics(full_text)

    # Word count heuristic: longer questions tend to be more complex
    word_count = len(question.split())
    length_bonus = 1 if word_count > 60 else 0

    # Determine difficulty
    if expert_hits >= 1:
        difficulty = "Expert"
        base_score = 95
        rationale_fragments = [f"Expert-level signal detected ({expert_hits} pattern(s))"]
    elif hard_hits >= 1 or (medium_hits >= 2 and length_bonus):
        difficulty = "Hard"
        base_score = 75
        rationale_fragments = [f"Hard-level signals detected ({hard_hits} pattern(s))"]
        if length_bonus:
            rationale_fragments.append("Question length suggests multi-step solution")
    elif medium_hits >= 1:
        difficulty = "Medium"
        base_score = 50
        rationale_fragments = [f"Medium-level signals detected ({medium_hits} pattern(s))"]
    elif easy_hits >= 1:
        difficulty = "Easy"
        base_score = 25
        rationale_fragments = [f"Basic concept signals detected ({easy_hits} pattern(s))"]
    else:
        # Default heuristics
        if word_count > 80:
            difficulty = "Medium"
            base_score = 45
            rationale_fragments = ["No strong signals; question length suggests moderate complexity"]
        else:
            difficulty = "Easy"
            base_score = 20
            rationale_fragments = ["No strong complexity signals detected; assumed introductory level"]

    if topics:
        rationale_fragments.append(f"Topics identified: {', '.join(topics)}")
    if context:
        rationale_fragments.append(f"Context: {context.strip()}")

    return {
        "success": True,
        "question": question.strip(),
        "difficulty": difficulty,
        "difficulty_score": base_score,
        "rationale": ". ".join(rationale_fragments) + ".",
        "detected_topics": topics,
        "preparation_time": DIFFICULTY_PREP_TIME[difficulty],
        "signal_counts": {
            "easy": easy_hits,
            "medium": medium_hits,
            "hard": hard_hits,
            "expert": expert_hits,
        },
    }


def calibrate_question_batch(
    questions: List[str],
    context: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Calibrates a list of interview questions and returns a summary report.
    """
    if not questions:
        return {"success": False, "error": "At least one question is required."}

    results = [calibrate_question_difficulty(q, context) for q in questions]
    successful = [r for r in results if r["success"]]

    distribution: Dict[str, int] = {"Easy": 0, "Medium": 0, "Hard": 0, "Expert": 0}
    for r in successful:
        distribution[r["difficulty"]] += 1

    overall_difficulty = max(
        (r["difficulty"] for r in successful),
        key=lambda d: DIFFICULTY_ORDER[d],
        default="Easy",
    )

    return {
        "success": True,
        "total_questions": len(questions),
        "results": results,
        "distribution": distribution,
        "overall_difficulty": overall_difficulty,
        "preparation_time": DIFFICULTY_PREP_TIME[overall_difficulty],
    }
