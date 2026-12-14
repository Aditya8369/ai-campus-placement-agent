import re
from datetime import datetime, timezone
from typing import Any, Dict, List

WORDS_PER_MINUTE_SPEAKING = 145

DOMAIN_FOLLOWUP_RULES: List[Dict[str, Any]] = [
    {
        "keywords": {"sql", "postgresql", "mysql", "sqlite", "mongodb", "database", "db"},
        "question": "How did you design your database schema and indexes, and what happens to query latency when table size grows 100x?",
    },
    {
        "keywords": {"redis", "cache", "caching", "memcached"},
        "question": "What cache eviction and invalidation strategy did you choose, and how do you prevent cache stampedes on cold keys?",
    },
    {
        "keywords": {"kafka", "rabbitmq", "sqs", "celery", "queue", "async", "worker"},
        "question": "How do you guarantee idempotency and handle poison-pill messages or worker retries in your async pipeline?",
    },
    {
        "keywords": {"docker", "kubernetes", "aws", "gcp", "azure", "ci/cd", "github actions"},
        "question": "Walk me through your deployment pipeline—how do you handle zero-downtime rollouts, secrets management, and health checks?",
    },
    {
        "keywords": {"llm", "gemini", "openai", "ai", "ml", "rag", "whisper", "assemblyai", "pytorch"},
        "question": "How did you handle model latency, hallucinations or edge-case inputs, and fallback behavior when the AI service times out?",
    },
    {
        "keywords": {"react", "next.js", "angular", "vue", "typescript", "javascript", "frontend"},
        "question": "How did you structure client-side state management, error boundaries, and network failure handling on slow connections?",
    },
    {
        "keywords": {"fastapi", "flask", "django", "node.js", "express", "spring", "rest", "graphql"},
        "question": "How did you enforce input validation, authentication/authorization, and rate limiting across your API endpoints?",
    },
]


class ProjectPitchError(Exception):
    """Raised when project pitch inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_tech_stack(raw_stack: str) -> List[str]:
    items = [
        tok.strip()
        for tok in re.split(r"[,;\n|/]+", raw_stack or "")
        if tok.strip()
    ]
    seen: set[str] = set()
    unique: List[str] = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique[:16]


def _ensure_terminal_punctuation(text: str) -> str:
    cleaned = " ".join((text or "").split()).strip()
    if not cleaned:
        return ""
    if cleaned[-1] not in ".!?":
        return f"{cleaned}."
    return cleaned


def _generate_followup_questions(
    tech_list: List[str],
    architecture_notes: str,
    bug_tradeoff_notes: str,
    metrics_notes: str,
) -> List[str]:
    combined_lower = (
        f"{' '.join(tech_list)} {architecture_notes} {bug_tradeoff_notes}"
    ).lower()

    questions: List[str] = []
    for rule in DOMAIN_FOLLOWUP_RULES:
        if any(
            re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", combined_lower)
            for kw in rule["keywords"]
        ):
            questions.append(rule["question"])

    questions.append(
        "If you had two more weeks to evolve this project for 10x production traffic, what is the single biggest bottleneck you would refactor first?"
    )
    if not re.search(r"\d", metrics_notes or ""):
        questions.append(
            "How did you benchmark or validate that your solution improved reliability or speed compared to a baseline?"
        )

    return questions[:5]


def build_four_part_project_pitch(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transforms a student's project inputs into a crisp, spoken-ready
    4-Part Engineering Interview Pitch:
      1. Problem
      2. Architecture
      3. Hardest Bug / Trade-off
      4. Measurable Impact
    along with spoken duration estimates and likely interviewer follow-up questions.
    """
    if not isinstance(payload, dict):
        raise ProjectPitchError("Invalid project pitch payload.")

    project_name = str(payload.get("project_name") or "").strip()
    if not project_name:
        raise ProjectPitchError("Project name is required.")

    repo_url = str(payload.get("repo_url") or "").strip()[:240]
    role_context = str(payload.get("role_context") or "Solo Full-Stack Builder").strip()[:120]

    problem_raw = str(payload.get("problem_statement") or "").strip()
    if len(problem_raw) < 15:
        raise ProjectPitchError(
            "Please provide a clear problem statement (at least 15 characters)."
        )

    tech_list = _parse_tech_stack(str(payload.get("tech_stack") or ""))
    if not tech_list:
        raise ProjectPitchError(
            "Please list at least one technology in the tech stack (e.g., Python, FastAPI, PostgreSQL)."
        )

    arch_raw = str(payload.get("architecture_notes") or "").strip()
    if len(arch_raw) < 15:
        raise ProjectPitchError(
            "Please provide architecture notes describing how components interact (at least 15 characters)."
        )

    bug_raw = str(payload.get("bug_tradeoff") or "").strip()
    metrics_raw = str(payload.get("impact_metrics") or "").strip()

    stack_phrase = (
        ", ".join(tech_list[:6])
        if len(tech_list) <= 6
        else f"{', '.join(tech_list[:5])}, and {tech_list[5]}"
    )

    part_problem = (
        f"I built {project_name} ({role_context}) to solve a concrete bottleneck: "
        f"{_ensure_terminal_punctuation(problem_raw)}"
    )

    part_architecture = (
        f"Under the hood, I engineered the system using {stack_phrase}. "
        f"{_ensure_terminal_punctuation(arch_raw)}"
    )

    if bug_raw:
        part_bug_tradeoff = (
            f"The hardest technical challenge I hit was: {_ensure_terminal_punctuation(bug_raw)}"
        )
    else:
        part_bug_tradeoff = (
            f"A key architectural trade-off I balanced was keeping the {tech_list[0]} core modular and low-latency "
            "while handling edge-case failures gracefully without over-engineering early infrastructure."
        )

    if metrics_raw:
        part_impact = (
            f"As a result, {_ensure_terminal_punctuation(metrics_raw)}"
        )
    else:
        part_impact = (
            "As a result, the project delivered an end-to-end tested workflow with clean separation of concerns, "
            "reproducible local setup, and measurable reliability improvements."
        )

    parts: List[Dict[str, str]] = [
        {
            "step": "1",
            "id": "problem",
            "title": "1. Problem",
            "script": part_problem,
        },
        {
            "step": "2",
            "id": "architecture",
            "title": "2. Architecture",
            "script": part_architecture,
        },
        {
            "step": "3",
            "id": "bug_tradeoff",
            "title": "3. Hardest Bug / Trade-off",
            "script": part_bug_tradeoff,
        },
        {
            "step": "4",
            "id": "measurable_impact",
            "title": "4. Measurable Impact",
            "script": part_impact,
        },
    ]

    full_spoken_script = "\n\n".join(p["script"] for p in parts)
    word_count = len([w for w in full_spoken_script.split() if w])
    estimated_seconds = max(25, round((word_count / WORDS_PER_MINUTE_SPEAKING) * 60))

    followups = _generate_followup_questions(
        tech_list=tech_list,
        architecture_notes=arch_raw,
        bug_tradeoff_notes=bug_raw,
        metrics_notes=metrics_raw,
    )

    pitch_result = {
        "project_name": project_name[:120],
        "repo_url": repo_url,
        "role_context": role_context,
        "tech_stack": tech_list,
        "parts": parts,
        "full_spoken_script": full_spoken_script,
        "word_count": word_count,
        "estimated_speaking_seconds": estimated_seconds,
        "followup_questions": followups,
    }
    pitch_result["markdown_export"] = render_project_pitch_markdown(pitch_result)
    return pitch_result


def render_project_pitch_markdown(pitch: Dict[str, Any]) -> str:
    lines: List[str] = [
        f"# Interview Project Pitch — {pitch['project_name']}",
        "",
        f"- **Role / Context:** {pitch['role_context']}",
        f"- **Tech Stack:** {', '.join(pitch['tech_stack'])}",
    ]
    if pitch.get("repo_url"):
        lines.append(f"- **Repository / Live Link:** {pitch['repo_url']}")
    lines.extend(
        [
            f"- **Estimated Spoken Delivery:** ~{pitch['estimated_speaking_seconds']} seconds ({pitch['word_count']} words)",
            f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            "",
            "## 4-Part Interview Walkthrough (Problem -> Architecture -> Trade-off -> Impact)",
            "",
        ]
    )

    for part in pitch["parts"]:
        lines.append(f"### {part['title']}")
        lines.append(part["script"])
        lines.append("")

    lines.extend(["## Likely Interviewer Follow-Up Questions", ""])
    for idx, q in enumerate(pitch.get("followup_questions", []), start=1):
        lines.append(f"{idx}. {q}")

    lines.append("")
    return "\n".join(lines)
