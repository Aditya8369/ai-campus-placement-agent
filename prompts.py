"""

# ==============================================================================
# Prompt Registry Versioning
# Bump the corresponding semantic version whenever a prompt template or its
# expected JSON output schema changes.
# ==============================================================================

PROMPT_REGISTRY_VERSION = "2.1.0"

PROMPT_VERSIONS = {
    "analysis": "2.1.0",
    "interview_eval": "1.2.0",
    "coding_problem": "1.1.0",
    "coding_eval": "1.1.0",
    "star": "1.1.0",
    "outreach": "1.0.0",
    "self_intro": "1.0.0",
    "self_intro_practice": "1.0.0",
    "gd_evaluation": "1.0.0",
    "bullet_rewrite": "1.1.0",
}


def get_prompt_version(prompt_key: str) -> str:
    """Return the semantic version string for a registered prompt key."""
    return PROMPT_VERSIONS.get(prompt_key, "0.0.0")


def get_all_prompt_versions() -> dict:
    """Return a copy of all registered prompt versions."""
    return dict(PROMPT_VERSIONS)

