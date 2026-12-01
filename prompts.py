"""
Backward-compatible Prompt Registry Facade (#984).

All prompt text and version metadata live as individual files in the `prompts/` directory
and are validated and loaded through `utils.prompt_loader`. Keeping module-level names here
ensures existing callers and tests referencing `prompts.*` continue to work while keeping
zero prompt strings inline in Python code.
"""

from utils.prompt_loader import (
    MissingPromptPlaceholderError,
    PromptTemplate,
    PromptTemplateError,
    RenderedPrompt,
    clear_prompt_cache,
    get_prompt_version,
    list_prompts,
    load_all_prompts,
    load_prompt,
    render_prompt,
)

_TEMPLATE_ATTR_MAP = {
    "ANALYSIS_SYSTEM_INSTRUCTION": ("analysis", "system"),
    "ANALYSIS_USER_PROMPT_TEMPLATE": ("analysis", "user"),
    "ANALYSIS_JSON_RETRY_TEMPLATE": ("analysis_json_retry", "user"),
    "SUMMARY_SYSTEM_INSTRUCTION": ("summary", "system"),
    "SUMMARY_USER_PROMPT_TEMPLATE": ("summary", "user"),
    "INTERVIEW_EVAL_SYSTEM_INSTRUCTION": ("interview_eval", "system"),
    "INTERVIEW_EVAL_USER_PROMPT_TEMPLATE": ("interview_eval", "user"),
    "CODING_PROBLEM_SYSTEM_INSTRUCTION": ("coding_problem", "system"),
    "CODING_PROBLEM_PROMPT_TEMPLATE": ("coding_problem", "user"),
    "CODING_EVAL_SYSTEM_INSTRUCTION": ("coding_eval", "system"),
    "CODING_EVAL_PROMPT_TEMPLATE": ("coding_eval", "user"),
    "STAR_SYSTEM_INSTRUCTION": ("star_eval", "system"),
    "STAR_USER_PROMPT_TEMPLATE": ("star_eval", "user"),
    "OUTREACH_SYSTEM_INSTRUCTION": ("outreach", "system"),
    "OUTREACH_USER_PROMPT_TEMPLATE": ("outreach", "user"),
    "COVER_LETTER_SYSTEM_INSTRUCTION": ("cover_letter", "system"),
    "COVER_LETTER_USER_PROMPT_TEMPLATE": ("cover_letter", "user"),
    "SELF_INTRO_SYSTEM_INSTRUCTION": ("self_intro", "system"),
    "SELF_INTRO_USER_PROMPT_TEMPLATE": ("self_intro", "user"),
    "SELF_INTRO_PRACTICE_SYSTEM_INSTRUCTION": ("self_intro_practice", "system"),
    "SELF_INTRO_PRACTICE_USER_PROMPT_TEMPLATE": ("self_intro_practice", "user"),
    "GD_EVALUATION_SYSTEM_INSTRUCTION": ("gd_evaluation", "system"),
    "GD_EVALUATION_USER_PROMPT_TEMPLATE": ("gd_evaluation", "user"),
    "BULLET_REWRITE_SYSTEM_INSTRUCTION": ("bullet_rewrite", "system"),
    "BULLET_REWRITE_USER_PROMPT_TEMPLATE": ("bullet_rewrite", "user"),
    "BULLET_OPTIMIZER_SYSTEM_INSTRUCTION": ("bullet_optimizer", "system"),
    "BULLET_OPTIMIZER_PROMPT_TEMPLATE": ("bullet_optimizer", "user"),
    "FOLLOW_UP_NOTE_SYSTEM_INSTRUCTION": ("follow_up_note", "system"),
    "FOLLOW_UP_NOTE_USER_PROMPT_TEMPLATE": ("follow_up_note", "user"),
    "PROJECT_DEEP_DIVE_QUESTIONS_SYSTEM_INSTRUCTION": ("project_deep_dive_questions", "system"),
    "PROJECT_DEEP_DIVE_QUESTIONS_USER_PROMPT_TEMPLATE": ("project_deep_dive_questions", "user"),
    "PROJECT_DEEP_DIVE_EVAL_SYSTEM_INSTRUCTION": ("project_deep_dive_eval", "system"),
    "PROJECT_DEEP_DIVE_EVAL_USER_PROMPT_TEMPLATE": ("project_deep_dive_eval", "user"),
    "LINKEDIN_RECOMMENDATIONS_SYSTEM_INSTRUCTION": ("linkedin_recommendations", "system"),
    "LINKEDIN_RECOMMENDATIONS_USER_PROMPT_TEMPLATE": ("linkedin_recommendations", "user"),
    "LINKEDIN_ASSETS_SYSTEM_INSTRUCTION": ("linkedin_assets", "system"),
    "LINKEDIN_ASSETS_USER_PROMPT_TEMPLATE": ("linkedin_assets", "user"),
    "HR_ANSWER_REVIEW_SYSTEM_INSTRUCTION": ("hr_answer_review", "system"),
    "HR_ANSWER_REVIEW_USER_PROMPT_TEMPLATE": ("hr_answer_review", "user"),
}


def __getattr__(name: str):
    spec = _TEMPLATE_ATTR_MAP.get(name)
    if spec is None:
        raise AttributeError(f"module 'prompts' has no attribute {name!r}")
    template_name, part = spec
    tpl = load_prompt(template_name)
    return tpl.system_instruction if part == "system" else tpl.user_template


def __dir__():
    return sorted(set(globals().keys()) | set(_TEMPLATE_ATTR_MAP.keys()))


__all__ = [
    "MissingPromptPlaceholderError",
    "PromptTemplate",
    "PromptTemplateError",
    "RenderedPrompt",
    "clear_prompt_cache",
    "get_prompt_version",
    "list_prompts",
    "load_all_prompts",
    "load_prompt",
    "render_prompt",
    *_TEMPLATE_ATTR_MAP.keys(),
]
