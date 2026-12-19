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
    simple_english: bool = False,
    managerial_eval: Dict[str, Any] | None = None,
) -> Dict[str, str]:
    """
    Produces a structured explanation grounded in the student's actual response.
    When ``simple_english=True``, uses shorter sentences and common words while
    keeping technical terms and adding short explanations.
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
        clarity_note = "No answer was entered. Try writing a short reply." if simple_english else "No answer text was provided to evaluate."
    elif avg_sentence_len > 35:
        if simple_english:
            clarity_note = (
                "Your first sentence is very long. "
                "Break it into short steps. "
                "This makes your answer easy to follow."
            )
        else:
            clarity_note = (
                "Your opening sentence is quite dense; breaking long explanations into shorter, "
                "structured points will make your reasoning easier to follow."
            )
    else:
        if simple_english:
            clarity_note = (
                "Your answer is clear and short. "
                "Use simple guide words like 'First' and 'Then' to show your steps."
            )
        else:
            clarity_note = (
                "Your phrasing is concise. Using explicit signposts (e.g., 'First...', 'As a result...') "
                "can make your structure even clearer."
            )

    # 2. Completeness analysis
    q_norm = (question_type or "").strip().lower()
    is_managerial = (q_norm == "managerial") or bool(managerial_eval)
    is_behavioral = q_norm == "behavioral"
    if is_managerial and isinstance(managerial_eval, dict):
        completeness_note = str(managerial_eval.get("outline_feedback_summary") or "").strip()
        if not completeness_note:
            criteria_list = managerial_eval.get("outline_criteria") or []
            completeness_note = (
                f"Managerial outline criteria to cover: {', '.join(criteria_list)}."
                if criteria_list
                else "Cover ownership, trade-offs, stakeholder communication, and outcome prevention."
            )
    elif word_count < 30:
        if simple_english:
            if is_behavioral:
                completeness_note = (
                    f"Your answer has {word_count} words, so it is short. "
                    "Add what you did and the Result (what changed at the end). "
                    "This completes your STAR (Situation, Task, Action, Result) story."
                )
            else:
                completeness_note = (
                    f"Your answer has {word_count} words, so it is short. "
                    "Explain your steps clearly. "
                    "Also mention time complexity (how fast it runs) and edge cases (unusual inputs)."
                )
        else:
            completeness_note = (
                f"At {word_count} words, this response is brief. "
                + (
                    "Include the specific Action you took and the measurable Result (STAR) to make it complete."
                    if is_behavioral
                    else "Expand on your approach, time/space complexity, and edge cases to make it complete."
                )
            )
    elif is_behavioral:
        if simple_english:
            completeness_note = (
                "Cover all four STAR parts (Situation, Task, Action, Result). "
                "State clearly what you did yourself."
            )
        else:
            completeness_note = (
                "Ensure all four STAR elements (Situation, Task, Action, Result) are explicitly covered, "
                "especially your individual contribution."
            )
    else:
        has_complexity = bool(re.search(r"\bO\([^)]+\)|complexity|time|space\b", text, re.IGNORECASE))
        if not has_complexity:
            if simple_english:
                completeness_note = (
                    "Add time complexity (how fast the code runs) and space complexity (how much memory it uses). "
                    "Mention any trade-offs (pros and cons) in your choice."
                )
            else:
                completeness_note = (
                    "Consider stating the time and space complexity and key trade-offs to make your technical answer complete."
                )
        else:
            if simple_english:
                completeness_note = (
                    "Your main idea is clear. "
                    "Check edge cases (unusual or empty inputs) to make it complete."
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
        example_note = (
            "Good job adding a real example or number. It makes your answer stronger."
            if simple_english
            else "You included a concrete example or metric, which helps ground your explanation."
        )
    else:
        if simple_english:
            example_note = (
                "Add one real example from your work. "
                "Share a project, a test case, or a number to prove your point."
            )
        else:
            example_note = (
                "Adding a concrete example (such as a specific project, test case, or measurable outcome) "
                "would better support your claims."
            )

    explanation = {
        "excerpt": excerpt,
        "clarity_note": clarity_note,
        "completeness_note": completeness_note,
        "example_note": example_note,
    }
    if isinstance(managerial_eval, dict) and managerial_eval.get("outline_feedback_summary"):
        explanation["outline_criteria_note"] = str(managerial_eval["outline_feedback_summary"])
    return explanation
