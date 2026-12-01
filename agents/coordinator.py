import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

import prompts
import config
from utils.analysis_cache import get_cached_analysis, set_cached_analysis
from utils.gemini import generate_structured_json
from utils.logger import bind_log_context, get_logger
from utils.gemini import (
    generate_json_response,
    stream_json_response_sections,
    create_safe_fallback_analysis_payload,
    AIResponseFormatError,
    scrub_api_key,
)
from agents.coordinator_schema import validate_coordinator_payload
from utils.prompt_security import (
    sanitize_untrusted_text,
    encapsulate_untrusted_input,
    detect_prompt_injection,
    strip_prompt_injection,
    build_secure_system_instruction,
    validate_ai_response_safety,
)

# Import specialized agents
from agents.resume_agent import ResumeAgent
from agents.job_match_agent import JobMatchAgent
from agents.skill_gap_agent import SkillGapAgent
from agents.roadmap_agent import RoadmapAgent
from agents.interview_agent import InterviewAgent
from utils.pdf_reader import standardize_resume_sections, format_standardized_resume
from utils.skill_evidence_mapper import map_skill_evidence

logger = logging.getLogger(__name__)

# Fallback or placeholder skill values to exclude from conflict validation
GENERIC_FALLBACK_SKILLS = frozenset({
    "general technical concepts"
})

class CoordinatorAgent:
    class CoordinatorAgent:
    """
    Orchestrates the single-call multi-agent placement analysis pipeline with
    context-bound structured logging and zero resume-text logging.
    """

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or getattr(Config, "GEMINI_MODEL", "gemini-2.5-flash")

    def _build_coordinator_prompt(
        self,
        resume_text: str,
        selected_options: Dict[str, Any],
    ) -> str:
        company_name = selected_options.get("company_name") or "General Tech Company"
        target_role = selected_options.get("target_role") or "Software Development Engineer"
        job_description = selected_options.get("job_description") or "Not provided"
        prompt_version = getattr(Config, "PROMPT_VERSION", "2026.12.1")

        return f"""
[PromptVersion: {prompt_version}]
You are the CoordinatorAgent for the AI Campus Placement Agent.
Analyze the candidate's resume against the target role and company, and return a single structured JSON response.

Target Company: {company_name}
Target Role: {target_role}
Job Description:
{job_description[:4000]}

Candidate Resume Text:
{resume_text[:8000]}
""".strip()

    def run(
        self,
        user_id: str,
        resume_text: str,
        selected_options: Optional[Dict[str, Any]] = None,
        bypass_cache: bool = False,
        analysis_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if analysis_id:
            bind_log_context(analysis_id=analysis_id)

        options = dict(selected_options or {})
        company = options.get("company_name") or "Unspecified"
        role = options.get("target_role") or "Unspecified"

        # Log character length only — NEVER log raw resume_text
        logger.info(
            "Starting placement analysis company=%s role=%s resume_chars=%d bypass_cache=%s",
            company,
            role,
            len(resume_text or ""),
            bypass_cache,
        )

        if not bypass_cache:
            cached_result = get_cached_analysis(
                user_id=user_id,
                extracted_text=resume_text,
                selected_options=options,
            )
            if cached_result is not None:
                logger.info("Analysis served from user cache company=%s role=%s", company, role)
                return cached_result

        logger.info("Executing CoordinatorAgent LLM pipeline model=%s", self.model_name)
        prompt = self._build_coordinator_prompt(resume_text=resume_text, selected_options=options)
        raw_result = generate_structured_json(prompt=prompt, model=self.model_name)

        if not isinstance(raw_result, dict):
            logger.error("CoordinatorAgent received non-dict payload type=%s", type(raw_result).__name__)
            raise ValueError("CoordinatorAgent received non-dictionary response from Gemini.")

        stored_result = set_cached_analysis(
            user_id=user_id,
            extracted_text=resume_text,
            selected_options=options,
            result_payload=raw_result,
        )
        logger.info("Completed placement analysis successfully company=%s role=%s", company, role)
        return stored_result