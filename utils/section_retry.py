import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Tuple

from config import Config
import prompts
from utils.gemini import (
    clear_last_used_model,
    generate_structured_json,
    get_last_generation_info,
    get_last_used_model,
)

logger = logging.getLogger(__name__)

_SECTION_PROMPT_TEMPLATES: Dict[str, str] = {
    "resume_analysis": "summary",
    "job_match": "section_retry_job_match",
    "skill_gaps": "section_retry_skill_gaps",
    "roadmap": "section_retry_roadmap",
    "interview_questions": "section_retry_interview_questions",
}

SUPPORTED_SECTIONS: Dict[str, Dict[str, str]] = {
    "resume_analysis": {
        "label": "Resume Analysis & Suggestions",
        "db_key": "resume_analysis",
    },
    "job_match": {
        "label": "Job Description Match",
        "db_key": "job_match",
    },
    "skill_gaps": {
        "label": "Skill Gap Remediation Matrix",
        "db_key": "skill_gaps",
    },
    "roadmap": {
        "label": "6-Week Study Roadmap",
        "db_key": "learning_roadmap",
    },
    "interview_questions": {
        "label": "Tailored Interview Questions",
        "db_key": "interview_questions",
    },
}


class SectionRetryError(Exception):
    """Raised when a targeted section retry fails validation or AI generation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _render_section_prompt(
    section_key: str,
    resume_text: str,
    job_description: str,
    company_name: str,
    target_role: str,
    simple_english: bool = False,
) -> prompts.RenderedPrompt:
    from utils.pii_redactor import redact_pii
    from utils.simple_english_settings import apply_simple_english_instruction

    masked_resume = redact_pii(resume_text or "")
    masked_jd = redact_pii(job_description or "")
    template_name = _SECTION_PROMPT_TEMPLATES[section_key]
    rendered = prompts.render_prompt(
        template_name,
        company_name=company_name or "General Tech Company",
        target_role=target_role or "Software Development Engineer",
        job_description=(masked_jd or "Not provided")[:4000],
        resume_text=masked_resume[:8000],
    )
    if simple_english:
        return prompts.RenderedPrompt(
            name=rendered.name,
            version=rendered.version,
            system_instruction=apply_simple_english_instruction(rendered.system_instruction, True),
            user_prompt=rendered.user_prompt,
        )
    return rendered


def _build_section_prompt(
    section_key: str,
    resume_text: str,
    job_description: str,
    company_name: str,
    target_role: str,
) -> str:
    return _render_section_prompt(
        section_key=section_key,
        resume_text=resume_text,
        job_description=job_description,
        company_name=company_name,
        target_role=target_role,
    ).user_prompt


def _validate_and_extract_payload(section_key: str, raw_response: Any) -> Any:
    if isinstance(raw_response, str):
        try:
            raw_response = json.loads(raw_response)
        except json.JSONDecodeError as exc:
            raise SectionRetryError(
                "AI returned malformed JSON while regenerating this section.", 502
            ) from exc

    if not isinstance(raw_response, dict):
        raise SectionRetryError("Unexpected AI response format for section retry.", 502)

    if section_key == "skill_gaps":
        items = raw_response.get("skill_gaps")
        if not isinstance(items, list) or len(items) == 0:
            raise SectionRetryError(
                "Regenerated skill gaps list was empty. Please try again.", 502
            )
        return items

    if section_key == "roadmap":
        weeks = raw_response.get("learning_roadmap")
        if not isinstance(weeks, list) or len(weeks) == 0:
            raise SectionRetryError(
                "Regenerated 6-week roadmap was empty. Please try again.", 502
            )
        return weeks

    if section_key == "interview_questions":
        questions = raw_response.get("interview_questions")
        if not isinstance(questions, list) or len(questions) == 0:
            raise SectionRetryError(
                "Regenerated interview questions list was empty. Please try again.", 502
            )
        return questions

    if section_key in ("resume_analysis", "job_match"):
        if not raw_response:
            raise SectionRetryError("Regenerated section payload was empty.", 502)
        return raw_response

    raise SectionRetryError(f"Unsupported section '{section_key}'.", 400)


def regenerate_failed_section(
    analysis_record: Dict[str, Any],
    section_key: str,
    simple_english: bool = False,
) -> Tuple[str, Any, Dict[str, Any]]:
    """
    Regenerates a single failed section using a targeted Gemini API call.

    Returns:
        (db_key, validated_section_data, ai_request_metadata)
    """
    if section_key not in SUPPORTED_SECTIONS:
        raise SectionRetryError(
            f"Invalid section '{section_key}'. Allowed sections: {', '.join(SUPPORTED_SECTIONS.keys())}",
            status_code=400,
        )

    analysis_id = str(analysis_record.get("id", ""))
    if analysis_id.startswith("demo-"):
        raise SectionRetryError(
            "Demo sample analyses are pre-bundled and do not make live Gemini AI requests.",
            status_code=400,
        )

    resume_text = (analysis_record.get("resume_text") or "").strip()
    if not resume_text:
        raise SectionRetryError(
            "Stored resume text is unavailable for this record; cannot regenerate section.",
            status_code=422,
        )

    rendered = _render_section_prompt(
        section_key=section_key,
        resume_text=resume_text,
        job_description=analysis_record.get("job_description") or "",
        company_name=analysis_record.get("company_name") or "",
        target_role=analysis_record.get("target_role") or "",
        simple_english=simple_english,
    )

    try:
        from utils.llm.service import get_provider

        model_name = get_provider().default_model
    except Exception:
        model_name = getattr(Config, "GEMINI_MODEL", "gemini-2.5-flash")
    requested_at = datetime.now(timezone.utc).isoformat()

    logger.info(
        "Triggering targeted Gemini AI request for analysis_id=%s section=%s model=%s",
        analysis_id,
        section_key,
        model_name,
    )

    clear_last_used_model()
    if simple_english:
        raw_output = generate_structured_json(
            prompt=rendered.user_prompt,
            system_instruction=rendered.system_instruction,
        )
    else:
        raw_output = generate_structured_json(prompt=rendered.user_prompt)
    validated_data = _validate_and_extract_payload(section_key, raw_output)
    db_key = SUPPORTED_SECTIONS[section_key]["db_key"]
    gen_info = get_last_generation_info()
    used_model = gen_info.get("model_name") or get_last_used_model() or model_name

    ai_meta = {
        "ai_request_made": True,
        "model": used_model,
        "model_name": used_model,
        "fallback_used": bool(gen_info.get("fallback_used")),
        "section": section_key,
        "section_label": SUPPORTED_SECTIONS[section_key]["label"],
        "prompt_version": rendered.version,
        "prompt_template": rendered.name,
        "requested_at": requested_at,
        "notice": (
            f"A targeted Gemini AI request ({used_model}) was executed to regenerate "
            f"'{SUPPORTED_SECTIONS[section_key]['label']}'. All other existing sections remained unchanged."
        ),
    }

    return db_key, validated_data, ai_meta
