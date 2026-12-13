"""
Grounded Interview Feedback Explainer.
======================================
Generates response-grounded explanations pointing to a relevant excerpt of the
student's answer and explaining what could be clearer, more complete, or better
supported by an example.
"""

import re
from typing import Any, Dict


def build_feedback_explanation(
    answer: str,
    question_type: str = "Technical",
    evaluation_results: Dict[str, Any] | None = None,
) -> Dict[str, str]:
    """
    Produces a structured explanation grounded in the student's actual response.
    """
    text = (answer or "").strip()
    words = text.split()
    word_count = len(words)

    # Extract a short relevant excerpt from the student's response
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if sentences:
        excerpt = sentences[0]
        if len(excerpt) > 140:
            excerpt = excerpt[:137].rstrip() + "..."
    elif text:
        excerpt = text[:137].rstrip() + ("..." if len(text) > 140 else "")
    else:
        excerpt = "(No response text provided)"

    # 1. Clarity analysis
    avg_sentence_len = word_count / max(1, len(sentences))
    if word_count == 0:
        clarity_note = "No answer text was provided to evaluate."
    elif avg_sentence_len > 35:
        clarity_note = (
            "Your opening sentence is quite dense; breaking long explanations into shorter, "
            "structured points will make your reasoning easier to follow."
        )
    else:
        clarity_note = (
            "Your phrasing is concise. Using explicit signposts (e.g., 'First...', 'As a result...') "
            "can make your structure even clearer."
        )

    # 2. Completeness analysis
    is_behavioral = (question_type or "").strip().lower() == "behavioral"
    if word_count < 30:
        completeness_note = (
            f"At {word_count} words, this response is brief. "
            + (
                "Include the specific Action you took and the measurable Result (STAR) to make it complete."
                if is_behavioral
                else "Expand on your approach, time/space complexity, and edge cases to make it complete."
            )
        )
    elif is_behavioral:
        completeness_note = (
            "Ensure all four STAR elements (Situation, Task, Action, Result) are explicitly covered, "
            "especially your individual contribution."
        )
    else:
        has_complexity = bool(re.search(r"\bO\([^)]+\)|complexity|time|space\b", text, re.IGNORECASE))
        if not has_complexity:
            completeness_note = (
                "Consider stating the time and space complexity and key trade-offs to make your technical answer complete."
            )
        else:
            completeness_note = "Good coverage of core reasoning; double-check that boundary/edge cases are addressed."

    # 3. Example support analysis
    has_example = bool(
        re.search(
            r"\b(for example|for instance|such as|e\.g\.|in my project|we built|reduced|improved|\d+%)\b",
            text,
            re.IGNORECASE,
        )
    )
    if has_example:
        example_note = "You included a concrete example or metric, which helps ground your explanation."
    else:
        example_note = (
            "Adding a concrete example (such as a specific project, test case, or measurable outcome) "
            "would better support your claims."
        )

    return {
        "excerpt": excerpt,
        "clarity_note": clarity_note,
        "completeness_note": completeness_note,
        "example_note": example_note,
    }
