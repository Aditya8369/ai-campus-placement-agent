"""
Analysis Cost & Token Estimation Subsystem (utils/analysis_cost_estimator.py)
=============================================================================
Computes pre-submission token count and monetary cost estimations for resume
evaluations, ATS scoring, and placement analyses before students trigger AI
calls (Issue #794).
"""

import math
import logging
from typing import Dict, Any, Optional

from utils.database import (
    COST_PER_PROMPT_TOKEN,
    COST_PER_CANDIDATE_TOKEN,
    calculate_gemini_call_cost,
)

logger = logging.getLogger(__name__)

# Base system instructions and structured schema overhead (approximate prompt tokens)
BASE_PROMPT_OVERHEAD_TOKENS = 1200

# Average expected output tokens generated for complete evaluation report
TYPICAL_OUTPUT_TOKENS = 1800

# USD to INR conversion rate for localized student display
USD_TO_INR_RATE = 86.5


def estimate_tokens_from_text(text: str) -> int:
    """
    Estimates token count for plain text.
    Standard heuristic for Gemini flash models: ~4 characters per token (or ~0.75 words per token).
    """
    if not text:
        return 0
    clean_text = text.strip()
    char_count = len(clean_text)
    word_count = len(clean_text.split())

    # Weighted estimate combining character density and word boundaries
    tokens_by_chars = math.ceil(char_count / 4.0)
    tokens_by_words = math.ceil(word_count * 1.33)
    return max(1, math.ceil((tokens_by_chars + tokens_by_words) / 2.0))


def calculate_analysis_cost_estimation(
    resume_text: str = "",
    job_description: str = "",
    target_company: str = "",
    target_role: str = "",
    include_interview_prep: bool = True,
) -> Dict[str, Any]:
    """
    Calculates detailed prompt tokens, expected candidate output tokens,
    and estimated cost in USD and INR before submission.
    """
    resume_tokens = estimate_tokens_from_text(resume_text)
    jd_tokens = estimate_tokens_from_text(job_description)
    metadata_tokens = estimate_tokens_from_text(f"{target_company} {target_role}")

    # Prompt tokens = user input + system prompt & template overhead
    prompt_tokens = BASE_PROMPT_OVERHEAD_TOKENS + resume_tokens + jd_tokens + metadata_tokens

    # Adjust expected output tokens if interview prep questions are included
    expected_output_tokens = TYPICAL_OUTPUT_TOKENS
    if include_interview_prep:
        expected_output_tokens += 600

    total_tokens = prompt_tokens + expected_output_tokens

    # Monetary cost calculation
    cost_usd = calculate_gemini_call_cost(prompt_tokens, expected_output_tokens)
    cost_inr = round(cost_usd * USD_TO_INR_RATE, 4)

    # Complexity tiers: Low, Medium, High
    if total_tokens < 3000:
        complexity = "Low"
        tier_label = "Standard Quick Evaluation"
    elif total_tokens < 6000:
        complexity = "Medium"
        tier_label = "Comprehensive Match Analysis"
    else:
        complexity = "High"
        tier_label = "Deep Multi-Page & Extensive JD Evaluation"

    return {
        "success": True,
        "input_metrics": {
            "resume_chars": len(resume_text or ""),
            "resume_tokens": resume_tokens,
            "jd_chars": len(job_description or ""),
            "jd_tokens": jd_tokens,
            "system_overhead_tokens": BASE_PROMPT_OVERHEAD_TOKENS,
        },
        "tokens": {
            "estimated_prompt_tokens": prompt_tokens,
            "estimated_output_tokens": expected_output_tokens,
            "total_estimated_tokens": total_tokens,
        },
        "cost": {
            "estimated_cost_usd": cost_usd,
            "estimated_cost_inr": cost_inr,
            "formatted_usd": f"${cost_usd:.5f}",
            "formatted_inr": f"₹{cost_inr:.3f}",
        },
        "complexity": complexity,
        "tier_label": tier_label,
        "is_free_tier": True,
        "display_note": (
            f"Estimated ~{total_tokens:,} tokens ({tier_label}). "
            f"Included in student campus plan at zero direct charge."
        ),
    }
