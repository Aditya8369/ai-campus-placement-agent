"""
Versioned Prompt Template Loader & Validator (#984).

Loads structured prompt templates from the repository's `prompts/` directory, enforces
version headers and required placeholder checks at load and render time, and tracks
template versions so every AI output can record the exact prompt version used.
"""

from __future__ import annotations

import logging
import os
import re
import string
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

logger = logging.getLogger(__name__)

_DEFAULT_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
_VERSION_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")
_HEADER_KEY_PATTERN = re.compile(r"^#\s*([A-Za-z][A-Za-z0-9_-]*)\s*:\s*(.*)$")


class PromptTemplateError(ValueError):
    """Base error raised when a prompt template is missing, malformed, or invalid."""


class MissingPromptPlaceholderError(PromptTemplateError):
    """Raised when rendering a prompt template without all required placeholders."""

    def __init__(self, template_name: str, version: str, missing_placeholders: Iterable[str]):
        self.template_name = template_name
        self.version = version
        self.missing_placeholders = tuple(missing_placeholders)
        missing_str = ", ".join(self.missing_placeholders)
        super().__init__(
            f"Prompt template '{template_name}' (v{version}) is missing required "
            f"placeholder(s): {missing_str}"
        )


@dataclass(frozen=True)
class RenderedPrompt:
    """Rendered prompt pair plus provenance metadata for result tracking."""

    name: str
    version: str
    system_instruction: str
    user_prompt: str


def _extract_placeholders(text: str) -> List[str]:
    """Extracts unique placeholder field names using Python's string Formatter."""
    seen: List[str] = []
    for _, field_name, _, _ in string.Formatter().parse(text or ""):
        if field_name is None or field_name == "":
            continue
        root_name = field_name.split(".", 1)[0].split("[", 1)[0]
        if root_name and root_name not in seen:
            seen.append(root_name)
    return seen


@dataclass(frozen=True)
class PromptTemplate:
    """In-memory representation of a versioned prompt template file."""

    name: str
    version: str
    system_instruction: str
    user_template: str
    required_placeholders: Tuple[str, ...]
    key_instructions: Tuple[str, ...] = ()
    path: Optional[Path] = None

    def render(self, **kwargs: Any) -> RenderedPrompt:
        """
        Validates that all required placeholders are provided (non-None) and formats
        both system instruction and user template cleanly. Fails fast on missing keys.
        """
        missing = [
            key
            for key in self.required_placeholders
            if key not in kwargs or kwargs[key] is None
        ]
        if missing:
            raise MissingPromptPlaceholderError(
                template_name=self.name,
                version=self.version,
                missing_placeholders=missing,
            )

        try:
            rendered_system = self.system_instruction.format(**kwargs)
            rendered_user = self.user_template.format(**kwargs)
        except KeyError as exc:
            missing_key = str(exc).strip("'\"")
            raise MissingPromptPlaceholderError(
                template_name=self.name,
                version=self.version,
                missing_placeholders=[missing_key],
            ) from exc

        return RenderedPrompt(
            name=self.name,
            version=self.version,
            system_instruction=rendered_system.strip(),
            user_prompt=rendered_user.strip(),
        )


def get_prompts_dir(prompts_dir: Optional[Path] = None) -> Path:
    if prompts_dir is not None:
        return Path(prompts_dir)
    env_dir = os.getenv("PROMPTS_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    return _DEFAULT_PROMPTS_DIR


def parse_prompt_file(file_path: Path, expected_name: Optional[str] = None) -> PromptTemplate:
    """
    Parses a `.txt` prompt template file with metadata headers and `=== SYSTEM ===` /
    `=== USER ===` sections, validating version metadata and placeholder declarations.
    """
    if not file_path.exists():
        raise PromptTemplateError(f"Prompt template file not found: {file_path}")

    raw_text = file_path.read_text(encoding="utf-8")
    lines = raw_text.splitlines()

    headers: Dict[str, str] = {}
    body_start_idx = 0
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            body_start_idx = idx + 1
            continue
        match = _HEADER_KEY_PATTERN.match(stripped)
        if match:
            headers[match.group(1).strip().lower()] = match.group(2).strip()
            body_start_idx = idx + 1
            continue
        if stripped.startswith("#"):
            body_start_idx = idx + 1
            continue
        body_start_idx = idx
        break

    name = headers.get("prompt-name") or expected_name or file_path.stem
    version = headers.get("version", "").strip()
    if not version or not _VERSION_PATTERN.match(version):
        raise PromptTemplateError(
            f"Prompt template '{name}' ({file_path.name}) is missing a valid '# Version:' header."
        )

    body = "\n".join(lines[body_start_idx:]).strip()
    if "=== USER ===" not in body:
        raise PromptTemplateError(
            f"Prompt template '{name}' ({file_path.name}) must contain a '=== USER ===' section."
        )

    if "=== SYSTEM ===" in body:
        before_user, user_section = body.split("=== USER ===", 1)
        _, system_section = before_user.split("=== SYSTEM ===", 1)
    else:
        system_section = ""
        _, user_section = body.split("=== USER ===", 1)

    system_text = system_section.strip()
    user_text = user_section.strip()

    parsed_placeholders = _extract_placeholders(system_text)
    for ph in _extract_placeholders(user_text):
        if ph not in parsed_placeholders:
            parsed_placeholders.append(ph)

    declared_raw = headers.get("required-placeholders", "")
    if declared_raw.strip().lower() in ("", "none"):
        declared_placeholders: List[str] = []
    else:
        declared_placeholders = [
            item.strip() for item in declared_raw.split(",") if item.strip()
        ]

    # Fail fast if header declarations drift from placeholders present in the template body
    if "required-placeholders" in headers:
        undeclared = [p for p in parsed_placeholders if p not in declared_placeholders]
        unused = [p for p in declared_placeholders if p not in parsed_placeholders]
        if undeclared or unused:
            raise PromptTemplateError(
                f"Prompt template '{name}' placeholder mismatch: "
                f"undeclared={undeclared}, unused={unused}"
            )
        required_placeholders = tuple(declared_placeholders)
    else:
        required_placeholders = tuple(parsed_placeholders)

    key_inst_raw = headers.get("key-instructions", "")
    key_instructions = tuple(
        item.strip() for item in key_inst_raw.split("|") if item.strip()
    )

    return PromptTemplate(
        name=name,
        version=version,
        system_instruction=system_text,
        user_template=user_text,
        required_placeholders=required_placeholders,
        key_instructions=key_instructions,
        path=file_path,
    )


@lru_cache(maxsize=64)
def _load_prompt_cached(name: str, directory: str) -> PromptTemplate:
    clean_name = (name or "").strip()
    if not clean_name:
        raise PromptTemplateError("Prompt template name cannot be empty.")
    target_path = Path(directory) / f"{clean_name}.txt"
    return parse_prompt_file(target_path, expected_name=clean_name)


def clear_prompt_cache() -> None:
    """Clear the cached parsed prompt templates (useful in tests)."""
    _load_prompt_cached.cache_clear()


def load_prompt(name: str, prompts_dir: Optional[Path] = None) -> PromptTemplate:
    """Load and validate a prompt template by task name from `prompts/`."""
    resolved_dir = str(get_prompts_dir(prompts_dir))
    return _load_prompt_cached(name, resolved_dir)


def render_prompt(
    name: str,
    *,
    prompts_dir: Optional[Path] = None,
    **kwargs: Any,
) -> RenderedPrompt:
    """Load a prompt template by task name, validate placeholders, and render it."""
    tpl = load_prompt(name, prompts_dir=prompts_dir)
    return tpl.render(**kwargs)


def get_prompt_version(name: str, prompts_dir: Optional[Path] = None) -> str:
    """Return the version header string for a registered prompt template."""
    return load_prompt(name, prompts_dir=prompts_dir).version


def list_prompts(prompts_dir: Optional[Path] = None) -> List[str]:
    """Return sorted task names for all `.txt` templates under `prompts/`."""
    directory = get_prompts_dir(prompts_dir)
    if not directory.exists():
        return []
    return sorted(p.stem for p in directory.glob("*.txt") if p.is_file())


def load_all_prompts(prompts_dir: Optional[Path] = None) -> Dict[str, PromptTemplate]:
    """Load and validate every template in `prompts/`."""
    directory = get_prompts_dir(prompts_dir)
    return {
        name: load_prompt(name, prompts_dir=directory)
        for name in list_prompts(directory)
    }
