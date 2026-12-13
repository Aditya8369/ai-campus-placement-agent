"""Grounded project README generator for student portfolios."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

MIN_DESCRIPTION_CHARS = 25
MIN_DESCRIPTION_WORDS = 5

# Known technologies matched strictly when explicitly mentioned in the description/title.
KNOWN_TECHNOLOGIES: List[str] = [
    "Python",
    "JavaScript",
    "TypeScript",
    "Java",
    "C++",
    "C#",
    "Go",
    "Rust",
    "Ruby",
    "PHP",
    "Swift",
    "Kotlin",
    "HTML",
    "CSS",
    "React",
    "Next.js",
    "Vue",
    "Angular",
    "Svelte",
    "Node.js",
    "Express",
    "Flask",
    "Django",
    "FastAPI",
    "Spring Boot",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Redis",
    "GraphQL",
    "REST API",
    "Docker",
    "Kubernetes",
    "AWS",
    "Google Cloud",
    "Azure",
    "Firebase",
    "Git",
    "GitHub Actions",
    "Tailwind CSS",
    "Bootstrap",
    "Pandas",
    "NumPy",
    "Scikit-learn",
    "TensorFlow",
    "PyTorch",
    "LangChain",
    "Gemini",
    "OpenAI",
    "WebSockets",
    "Linux",
]


def _extract_grounded_technologies(text: str) -> List[str]:
    """Return only technologies explicitly mentioned in ``text``."""
    found: List[str] = []
    seen_lower = set()
    for tech in KNOWN_TECHNOLOGIES:
        escaped = re.escape(tech)
        pattern = rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])"
        if re.search(pattern, text, flags=re.IGNORECASE):
            key = tech.lower()
            if key not in seen_lower:
                seen_lower.add(key)
                found.append(tech)
    return found


def _extract_grounded_features(description: str) -> List[str]:
    """
    Extract feature bullets strictly from lines or sentences in ``description``.
    Never invents capabilities not stated in the input.
    """
    features: List[str] = []
    seen = set()

    for raw_line in description.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith(("-", "*", "•", "–")):
            cleaned = line.lstrip("-*•– ").strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                features.append(cleaned)

    if not features:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\s*;\s*", description.strip()) if s.strip()]
        for sentence in sentences:
            if sentence.lower() not in seen:
                seen.add(sentence.lower())
                features.append(sentence)

    return features


def extract_resume_projects(resume_text: str) -> List[Dict[str, str]]:
    """
    Extract project entries from resume text so students can pick one directly.
    """
    if not resume_text or not resume_text.strip():
        return []

    projects_text = resume_text
    try:
        from utils.pdf_reader import standardize_resume_sections

        sections = standardize_resume_sections(resume_text)
        projects_text = sections.get("projects") or resume_text
    except Exception:
        match = re.search(
            r"(?:^|\n)\s*(?:key\s+|academic\s+|personal\s+)?projects\s*:?\s*\n(.*?)(?:\n\s*(?:education|experience|skills|certifications|achievements)\b|\Z)",
            resume_text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if match:
            projects_text = match.group(1)

    try:
        from utils.resume_info_extractor import extract_projects_entries

        entries = extract_projects_entries(projects_text)
        results: List[Dict[str, str]] = []
        for entry in entries:
            title = (entry.get("title") or "").strip()
            desc = (entry.get("description") or "").strip()
            tech = (entry.get("technologies") or "").strip()
            combined = desc
            if tech and tech.lower() not in desc.lower():
                combined = f"{desc} Technologies: {tech}".strip()
            if title or combined:
                results.append({
                    "title": title or "Untitled Project",
                    "description": combined or title,
                    "technologies": tech,
                })
        return results
    except Exception:
        fallback_projects: List[Dict[str, str]] = []
        for raw_line in projects_text.splitlines():
            clean_line = raw_line.strip().lstrip("-•*– ").strip()
            if not clean_line or clean_line.lower() in {"projects", "key projects"}:
                continue
            narrative = re.search(
                r"\b(?:developed|built|engineered|created|architected|designed)\s+(?:a|an)?\s*(.+?)(?:\s+(?:using|with|in)\s+(.+?))?(?:\s+(?:supporting|that|which|to|\.|$)|$)",
                clean_line,
                flags=re.IGNORECASE,
            )
            title = narrative.group(1).strip() if narrative else clean_line[:60]
            fallback_projects.append({
                "title": title or "Untitled Project",
                "description": clean_line,
                "technologies": ", ".join(_extract_grounded_technologies(clean_line)),
            })
        return fallback_projects


def generate_project_readme(
    description: str,
    project_title: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generate a structured Markdown README outline strictly grounded in ``description``.

    Unknown details are represented with clearly marked ``[TODO: ...]`` placeholders
    rather than invented content.
    """
    cleaned_desc = (description or "").strip()
    words = [w for w in re.split(r"\s+", cleaned_desc) if w]

    if len(cleaned_desc) < MIN_DESCRIPTION_CHARS or len(words) < MIN_DESCRIPTION_WORDS:
        return {
            "success": False,
            "too_short": True,
            "error": (
                "Project description is too short. Please provide at least 5 words "
                "(25+ characters) describing what your project does and the tools used."
            ),
        }

    title = (project_title or "").strip() or "[TODO: Project Title]"
    combined_source = f"{title}\n{cleaned_desc}" if project_title else cleaned_desc

    technologies = _extract_grounded_technologies(combined_source)
    features = _extract_grounded_features(cleaned_desc)

    if features:
        features_md = "\n".join(f"- {item}" for item in features)
    else:
        features_md = "- [TODO: List the key features implemented in this project]"

    if technologies:
        tech_md = "\n".join(f"- {tech}" for tech in technologies)
    else:
        tech_md = "- [TODO: List the programming languages, frameworks, and tools used]"

    lines = [
        f"# {title}",
        "",
        "## Overview",
        cleaned_desc,
        "",
        "## Features",
        features_md,
        "",
        "## Tech Stack",
        tech_md,
        "",
        "## Setup",
        "1. Clone the repository: `[TODO: git clone <repository-url>]`",
        "2. Install dependencies: `[TODO: add dependency installation command]`",
        "3. Configure environment variables: `[TODO: list required environment variables, or remove if none]`",
        "",
        "## Usage",
        "- Run the application: `[TODO: add run/start command]`",
        "- Example workflow: `[TODO: add example input/output or usage steps]`",
        "",
        "## Screenshots",
        "![[TODO: Application Screenshot Alt Text]]([TODO: path/to/screenshot.png])",
        "",
        "## Future Work",
        "- [TODO: Add planned enhancements or next milestones]",
        "",
    ]

    markdown = "\n".join(lines)
    placeholders = re.findall(r"\[TODO:[^\]]+\]", markdown)

    return {
        "success": True,
        "too_short": False,
        "project_title": title,
        "markdown": markdown,
        "filename": "README.md",
        "detected_technologies": technologies,
        "extracted_features": features,
        "placeholders": placeholders,
    }
