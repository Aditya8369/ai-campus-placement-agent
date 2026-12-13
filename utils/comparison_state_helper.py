"""
Resume & Job-Description Comparison Missing-Data State Helper.
==============================================================
Distinguishes between:
- "no_matching_evidence": Both inputs were provided, but no matching evidence was found.
- "not_enough_input": Resume or job description input was missing or too short.
- "not_applicable": The criterion is not applicable to the target job description.
Provides a clear, actionable next step for each state.
"""

from typing import Any, Dict, Optional


def classify_comparison_state(
    resume_text: Optional[str] = None,
    job_description: Optional[str] = None,
    matched_count: Optional[int] = None,
    required_count: Optional[int] = None,
) -> Dict[str, str]:
    """
    Classifies the comparison state and returns:
    {
        "state": "matched" | "no_matching_evidence" | "not_enough_input" | "not_applicable",
        "label": human-readable label,
        "explanation": why this state occurred,
        "next_step": actionable guidance for the student,
    }
    """
    clean_resume = (resume_text or "").strip()
    clean_jd = (job_description or "").strip()

    if len(clean_resume) < 40 or len(clean_jd) < 30:
        return {
            "state": "not_enough_input",
            "label": "Not Enough Input",
            "explanation": (
                "Either your resume text or the target job description was too short or missing "
                "to perform a reliable comparison."
            ),
            "next_step": "Provide a complete resume and paste the full job description, then re-run the analysis.",
        }

    if required_count is not None and required_count == 0:
        return {
            "state": "not_applicable",
            "label": "Not Applicable",
            "explanation": "The target job description did not specify requirements for this comparison criterion.",
            "next_step": "No action needed unless the employer lists specific requirements later.",
        }

    if matched_count is not None and matched_count == 0:
        return {
            "state": "no_matching_evidence",
            "label": "No Matching Evidence",
            "explanation": (
                "Both your resume and the job description were analyzed, but no overlapping "
                "keywords or skill evidence were found."
            ),
            "next_step": (
                "Review the missing skills list and add concrete project bullets or coursework "
                "demonstrating relevant experience."
            ),
        }

    return {
        "state": "matched",
        "label": "Matched",
        "explanation": "Matching evidence was found between your resume and the job description.",
        "next_step": "Review any remaining gaps to further strengthen your match.",
    }
