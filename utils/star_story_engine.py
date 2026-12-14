import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

COMPETENCY_TAGS: Tuple[str, ...] = (
    "Ownership & Initiative",
    "Conflict Resolution & Teamwork",
    "Debugging Under Pressure",
    "Leadership & Mentoring",
    "Handling Ambiguity & Failure",
)

FILLER_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("basically", re.compile(r"\bbasically\b", re.IGNORECASE)),
    ("actually", re.compile(r"\bactually\b", re.IGNORECASE)),
    ("literally", re.compile(r"\bliterally\b", re.IGNORECASE)),
    ("kind of", re.compile(r"\bkind\s+of\b", re.IGNORECASE)),
    ("sort of", re.compile(r"\bsort\s+of\b", re.IGNORECASE)),
    ("you know", re.compile(r"\byou\s+know\b", re.IGNORECASE)),
    ("i mean", re.compile(r"\bi\s+mean\b", re.IGNORECASE)),
    ("just", re.compile(r"\bjust\b", re.IGNORECASE)),
    ("um / uh", re.compile(r"\b(?:um+|uh+|er+)\b", re.IGNORECASE)),
    ("like (hedge)", re.compile(r"\blike\b", re.IGNORECASE)),
)

WEAK_PASSIVE_PATTERNS: Tuple[Tuple[str, str, re.Pattern[str]], ...] = (
    (
        "Passive responsibility ('was responsible for')",
        "Replace with an active ownership verb such as 'architected', 'implemented', 'led', or 'resolved'.",
        re.compile(r"\b(?:was|were)\s+responsible\s+for\b", re.IGNORECASE),
    ),
    (
        "Passive task framing ('was tasked with' / 'was assigned')",
        "State your direct initiative directly (e.g., 'I scoped and delivered...').",
        re.compile(r"\b(?:was|were)\s+(?:tasked\s+with|assigned\s+to)\b", re.IGNORECASE),
    ),
    (
        "Diluted individual ownership ('we worked on' / 'our team did')",
        "In the Action block, clarify your specific individual contribution using 'I' rather than 'we'.",
        re.compile(r"\b(?:we\s+worked\s+on|we\s+did|our\s+team\s+built|we\s+decided)\b", re.IGNORECASE),
    ),
    (
        "Tentative hedge ('tried to' / 'attempted to')",
        "Describe the concrete engineering or execution step you completed instead of 'tried to'.",
        re.compile(r"\b(?:tried\s+to|attempted\s+to)\b", re.IGNORECASE),
    ),
    (
        "Vague contribution ('helped with' / 'assisted in')",
        "Specify the exact deliverable you owned (e.g., 'built the REST endpoint' instead of 'helped with the backend').",
        re.compile(r"\b(?:helped\s+(?:with|in|to)|assisted\s+(?:with|in))\b", re.IGNORECASE),
    ),
)

METRIC_PATTERN = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*%|\b\d+(?:\.\d+)?x\b|\b\d+\s*(?:ms|s|sec|seconds|mins|minutes|hours|days|users|requests|rps|kb|mb|gb|prs|issues)\b)",
    re.IGNORECASE,
)


class StarStoryError(Exception):
    """Raised when STAR behavioral story inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _clean_block_text(raw: Any, label: str, max_len: int = 2500) -> str:
    text = re.sub(r"\s+", " ", str(raw or "")).strip()
    if not text:
        raise StarStoryError(f"The '{label}' section cannot be empty.")
    if len(text) > max_len:
        raise StarStoryError(f"The '{label}' section exceeds {max_len} characters.")
    return text


def analyze_and_format_star_story(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Formats Situation, Task, Action, and Result blocks into a structured behavioral
    response while auditing weak passive phrasing, filler words, Action ownership,
    and quantified Result metrics.
    """
    if not isinstance(payload, dict):
        raise StarStoryError("Invalid request payload.")

    story_title = re.sub(r"\s+", " ", str(payload.get("story_title") or "Behavioral STAR Story")).strip()
    competency = str(payload.get("competency") or COMPETENCY_TAGS[0]).strip()
    if competency not in COMPETENCY_TAGS:
        competency = COMPETENCY_TAGS[0]

    situation = _clean_block_text(payload.get("situation"), "Situation")
    task = _clean_block_text(payload.get("task"), "Task")
    action = _clean_block_text(payload.get("action"), "Action")
    result = _clean_block_text(payload.get("result"), "Result")

    sections = {
        "Situation": situation,
        "Task": task,
        "Action": action,
        "Result": result,
    }

    filler_findings: List[Dict[str, Any]] = []
    passive_findings: List[Dict[str, str]] = []

    for sec_name, sec_text in sections.items():
        for filler_label, pattern in FILLER_PATTERNS:
            matches = pattern.findall(sec_text)
            if matches:
                filler_findings.append(
                    {
                        "section": sec_name,
                        "term": filler_label,
                        "count": len(matches),
                    }
                )

        for issue_label, suggestion, pattern in WEAK_PASSIVE_PATTERNS:
            if pattern.search(sec_text):
                passive_findings.append(
                    {
                        "section": sec_name,
                        "issue": issue_label,
                        "suggestion": suggestion,
                    }
                )

    has_quantified_result = bool(METRIC_PATTERN.search(result))
    action_uses_first_person = bool(re.search(r"\bI\b", action))

    total_filler_hits = sum(int(item["count"]) for item in filler_findings)
    score = 100
    score -= min(30, total_filler_hits * 4)
    score -= min(35, len(passive_findings) * 8)
    if not has_quantified_result:
        score -= 18
    if not action_uses_first_person:
        score -= 12

    combined_spoken = f"{situation} {task} {action} {result}"
    word_count = len([w for w in combined_spoken.split() if w])
    estimated_seconds = max(1, round((word_count / 135.0) * 60.0))

    if word_count < 75:
        score -= 8
        pace_note = "Concise (< 35s) — consider expanding technical trade-offs in Action."
    elif word_count > 260:
        score -= 7
        pace_note = "Long (> 115s) — trim background context so interviewers stay engaged."
    else:
        pace_note = "Ideal 45–95 second spoken interview pacing."

    score = max(0, min(100, score))

    coaching_tips: List[str] = []
    if not has_quantified_result:
        coaching_tips.append(
            "Add at least one concrete metric in Result (e.g., latency %, hours saved, users impacted, or bugs resolved)."
        )
    if not action_uses_first_person:
        coaching_tips.append(
            "Use explicit 'I' statements in the Action block so the interviewer can distinguish your work from team effort."
        )
    if not coaching_tips and not passive_findings and not filler_findings:
        coaching_tips.append(
            "Strong active ownership, clean delivery without filler words, and measurable impact."
        )

    formatted_script = (
        f"[SITUATION]\n{situation}\n\n"
        f"[TASK]\n{task}\n\n"
        f"[ACTION]\n{action}\n\n"
        f"[RESULT]\n{result}"
    )

    md_lines = [
        f"# STAR Behavioral Story: {story_title}",
        "",
        f"- **Target Competency:** {competency}",
        f"- **Readiness Score:** {score}/100",
        f"- **Estimated Delivery:** ~{estimated_seconds}s ({word_count} words @ 135 WPM)",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        "## Structured STAR Response",
        "",
        f"### 1. Situation\n{situation}",
        "",
        f"### 2. Task\n{task}",
        "",
        f"### 3. Action\n{action}",
        "",
        f"### 4. Result\n{result}",
        "",
    ]

    if passive_findings or filler_findings:
        md_lines.extend(["## Linguistic & Delivery Audit", ""])
        for pf in passive_findings:
            md_lines.append(f"- **[{pf['section']}] {pf['issue']}:** {pf['suggestion']}")
        for ff in filler_findings:
            md_lines.append(f"- **[{ff['section']}] Filler Word (`{ff['term']}`):** Detected {ff['count']}x — cut before speaking.")
        md_lines.append("")

    return {
        "story_title": story_title,
        "competency": competency,
        "score": score,
        "word_count": word_count,
        "estimated_seconds": estimated_seconds,
        "pace_note": pace_note,
        "has_quantified_result": has_quantified_result,
        "action_uses_first_person": action_uses_first_person,
        "sections": sections,
        "formatted_script": formatted_script,
        "filler_findings": filler_findings,
        "passive_findings": passive_findings,
        "coaching_tips": coaching_tips,
        "markdown_export": "\n".join(md_lines),
    }