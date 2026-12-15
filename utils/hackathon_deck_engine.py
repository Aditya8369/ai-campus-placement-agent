import re
from datetime import datetime, timezone
from typing import Any, Dict, List

WORDS_PER_MINUTE_PITCH = 145

PITCH_DURATION_PRESETS: Dict[str, Dict[str, Any]] = {
    "3_min": {
        "label": "3-Minute Lightning Pitch (435w total)",
        "total_seconds": 180,
        "slide_budgets": [
            {"slide_num": 1, "seconds": 25, "max_words": 60},
            {"slide_num": 2, "seconds": 25, "max_words": 60},
            {"slide_num": 3, "seconds": 40, "max_words": 95},
            {"slide_num": 4, "seconds": 45, "max_words": 110},
            {"slide_num": 5, "seconds": 25, "max_words": 60},
            {"slide_num": 6, "seconds": 20, "max_words": 50},
        ],
    },
    "5_min": {
        "label": "5-Minute Standard Finals Pitch (725w total)",
        "total_seconds": 300,
        "slide_budgets": [
            {"slide_num": 1, "seconds": 40, "max_words": 95},
            {"slide_num": 2, "seconds": 40, "max_words": 95},
            {"slide_num": 3, "seconds": 70, "max_words": 170},
            {"slide_num": 4, "seconds": 75, "max_words": 180},
            {"slide_num": 5, "seconds": 45, "max_words": 110},
            {"slide_num": 6, "seconds": 30, "max_words": 75},
        ],
    },
    "7_min": {
        "label": "7-Minute Deep-Dive Case Pitch (1,015w total)",
        "total_seconds": 420,
        "slide_budgets": [
            {"slide_num": 1, "seconds": 55, "max_words": 130},
            {"slide_num": 2, "seconds": 55, "max_words": 130},
            {"slide_num": 3, "seconds": 100, "max_words": 240},
            {"slide_num": 4, "seconds": 105, "max_words": 255},
            {"slide_num": 5, "seconds": 65, "max_words": 160},
            {"slide_num": 6, "seconds": 40, "max_words": 100},
        ],
    },
}


class HackathonDeckError(Exception):
    """Raised when hackathon deck outline inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _clean_sentence(text: str) -> str:
    cleaned = " ".join((text or "").split()).strip()
    if not cleaned:
        return ""
    return cleaned if cleaned[-1] in ".!?" else f"{cleaned}."


def _trim_to_word_budget(script: str, max_words: int) -> str:
    words = [w for w in script.split() if w]
    if len(words) <= max_words:
        return " ".join(words)
    trimmed = " ".join(words[:max_words]).rstrip(",;:")
    return trimmed if trimmed.endswith(".") else f"{trimmed}."


def _generate_judge_qa_prompts(
    tech_stack: str,
    business_impact: str,
    differentiator: str,
) -> List[Dict[str, str]]:
    stack_lower = (tech_stack or "").lower()
    qa_list: List[Dict[str, str]] = [
        {
            "category": "Differentiation & Moats",
            "question": "Why wouldn't an incumbent platform or a thin wrapper over a generic LLM replicate this in a weekend?",
            "suggested_angle": (
                f"Anchor on your domain-specific edge: {_clean_sentence(differentiator)}"
                if differentiator
                else "Highlight your deterministic validation pipeline, proprietary workflow integration, and measurable latency/reliability benchmarks."
            ),
        },
        {
            "category": "Scalability & Bottlenecks",
            "question": "What breaks first when concurrent usage jumps 100x on launch day, and how does your architecture handle it?",
            "suggested_angle": (
                f"Reference stateless horizontal scaling, caching, and async worker queues across {tech_stack}."
            ),
        },
        {
            "category": "Feasibility & Unit Economics",
            "question": "What is your per-user inference/infrastructure cost, and how does the solution sustain itself commercially?",
            "suggested_angle": (
                f"Quantify operational efficiency: {_clean_sentence(business_impact)}"
                if business_impact
                else "Detail lightweight local/cached execution paths that keep marginal per-request cost near zero."
            ),
        },
    ]

    if any(k in stack_lower for k in ("ai", "llm", "gemini", "openai", "ml", "rag", "whisper", "pytorch")):
        qa_list.append(
            {
                "category": "AI Reliability & Guardrails",
                "question": "How do you prevent hallucinations, privacy/PII leaks, or model timeouts during live user sessions?",
                "suggested_angle": "Explain structured schema validation, deterministic fallbacks, and input sanitization before model invocation.",
            }
        )
    else:
        qa_list.append(
            {
                "category": "Security & Data Integrity",
                "question": "How do you protect user data, enforce authorization, and prevent abuse on public endpoints?",
                "suggested_angle": "Walk through strict input validation, parameterized queries, rate limiting, and least-privilege access controls.",
            }
        )

    return qa_list


def generate_six_slide_hackathon_deck(payload: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise HackathonDeckError("Invalid hackathon deck payload.")

    project_title = str(payload.get("project_title") or "").strip()
    if not project_title:
        raise HackathonDeckError("Project or solution title is required.")

    hackathon_name = str(payload.get("hackathon_name") or "National Corporate Hackathon").strip()[:120]
    preset_key = str(payload.get("duration_preset") or "5_min").strip().lower()
    if preset_key not in PITCH_DURATION_PRESETS:
        preset_key = "5_min"

    preset = PITCH_DURATION_PRESETS[preset_key]
    budgets = preset["slide_budgets"]

    problem_raw = str(payload.get("problem_statement") or "").strip()
    if len(problem_raw) < 15:
        raise HackathonDeckError(
            "Please describe the problem statement (at least 15 characters)."
        )

    target_users = str(
        payload.get("target_users") or "Enterprise engineering teams and end-users impacted by manual bottlenecks"
    ).strip()
    tech_stack = str(payload.get("tech_stack") or "Python, FastAPI, React, PostgreSQL, Docker").strip()
    architecture_flow = str(payload.get("architecture_flow") or "").strip()
    if len(architecture_flow) < 15:
        raise HackathonDeckError(
            "Please describe your system architecture and demo flow (at least 15 characters)."
        )

    differentiator = str(
        payload.get("differentiator")
        or "Deterministic rule verification paired with low-latency modular execution"
    ).strip()
    metrics_impact = str(
        payload.get("metrics_impact")
        or "Cut end-to-end processing time by 65% with 99.9% uptime and full automated test coverage"
    ).strip()
    roadmap_next = str(
        payload.get("roadmap_next")
        or "Pilot deployment with 500+ users, enterprise SSO integration, and real-time telemetry dashboards"
    ).strip()

    slide_specs: List[Dict[str, Any]] = [
        {
            "slide_number": 1,
            "title": "Hook & Problem Validation",
            "visual_layout": "Bold 1-line problem stat + 3-icon pain-point breakdown",
            "on_slide_bullets": [
                f"Challenge: {_clean_sentence(problem_raw)}",
                "Status-quo workflows cause costly delays, manual errors, and poor visibility.",
                f"Introducing {project_title}: Built for {hackathon_name}.",
            ],
            "raw_script": (
                f"Judges, imagine losing critical hours every week to a preventable bottleneck: "
                f"{_clean_sentence(problem_raw)} Existing tools force teams into fragmented manual workarounds. "
                f"We built {project_title} for {hackathon_name} to eliminate this friction from day one."
            ),
        },
        {
            "slide_number": 2,
            "title": "Target Users & Existing Solution Gaps",
            "visual_layout": "User persona card + 2x2 Competitive Gap Matrix",
            "on_slide_bullets": [
                f"Primary Users: {_clean_sentence(target_users)}",
                f"Core Differentiator: {_clean_sentence(differentiator)}",
                "Zero steep onboarding curve; works out-of-the-box with existing workflows.",
            ],
            "raw_script": (
                f"Our primary users are {_clean_sentence(target_users)} Unlike legacy tools that are either overly rigid "
                f"or unverified black boxes, {project_title} stands out through {_clean_sentence(differentiator)} "
                f"This directly closes the usability and reliability gap users face today."
            ),
        },
        {
            "slide_number": 3,
            "title": "System Architecture & Tech Stack",
            "visual_layout": "Clean 4-block architecture diagram (Client -> API -> Engine -> Store)",
            "on_slide_bullets": [
                f"Core Stack: {tech_stack}",
                f"End-to-End Pipeline: {_clean_sentence(architecture_flow)}",
                "Modular, stateless services with strict input validation and fault isolation.",
            ],
            "raw_script": (
                f"Under the hood, {project_title} is engineered with {tech_stack}. "
                f"{_clean_sentence(architecture_flow)} By keeping components decoupled and validating payloads at every boundary, "
                f"our architecture stays fast, auditable, and easy to scale horizontally."
            ),
        },
        {
            "slide_number": 4,
            "title": "Live Product Demo & Core Workflow",
            "visual_layout": "3-step annotated UI walkthrough / live screen demo",
            "on_slide_bullets": [
                "Step 1: Structured input ingestion with instant validation feedback.",
                "Step 2: Real-time processing engine executes core business logic.",
                "Step 3: Actionable output dashboard + one-click export.",
            ],
            "raw_script": (
                f"Let's walk through the live workflow in {project_title}. First, the user submits their input and receives "
                f"immediate validation. Second, our core engine processes the request in real time. Finally, the user gets "
                f"clear, actionable results ready for immediate export—completing the entire cycle in seconds."
            ),
        },
        {
            "slide_number": 5,
            "title": "Benchmarks, Feasibility & Measurable Impact",
            "visual_layout": "3 KPI metric callout cards (Speed, Accuracy/Reliability, Cost)",
            "on_slide_bullets": [
                f"Measured Impact: {_clean_sentence(metrics_impact)}",
                "Automated unit & integration test suite verifying edge-case resilience.",
                "Lean resource footprint keeps cloud hosting costs predictable at scale.",
            ],
            "raw_script": (
                f"We validated {project_title} against concrete engineering benchmarks: {_clean_sentence(metrics_impact)} "
                f"Because our core pipeline avoids redundant compute overhead, it remains commercially feasible "
                f"for both campus-wide rollouts and high-volume enterprise deployments."
            ),
        },
        {
            "slide_number": 6,
            "title": "30-60-90 Day Roadmap & Execution",
            "visual_layout": "3-phase timeline + closing call-to-action",
            "on_slide_bullets": [
                f"Next Milestones: {_clean_sentence(roadmap_next)}",
                "Production hardening, telemetry observability, and role-based access.",
                f"Thank you — Ready for Judge Q&A on {project_title}.",
            ],
            "raw_script": (
                f"Looking ahead over the next 90 days, our roadmap focuses on {_clean_sentence(roadmap_next)} "
                f"With a working, tested MVP already live today, our team is ready to take {project_title} into production. "
                f"Thank you, and we welcome your questions."
            ),
        },
    ]

    slides: List[Dict[str, Any]] = []
    total_script_words = 0

    for spec, budget in zip(slide_specs, budgets):
        max_w = int(budget["max_words"])
        sec_budget = int(budget["seconds"])
        script = _trim_to_word_budget(spec["raw_script"], max_w)
        actual_words = len([w for w in script.split() if w])
        total_script_words += actual_words
        est_sec = max(10, round((actual_words / WORDS_PER_MINUTE_PITCH) * 60))

        slides.append(
            {
                "slide_number": spec["slide_number"],
                "title": spec["title"],
                "visual_layout": spec["visual_layout"],
                "on_slide_bullets": spec["on_slide_bullets"],
                "speaker_script": script,
                "time_budget_seconds": sec_budget,
                "word_budget": max_w,
                "actual_words": actual_words,
                "estimated_seconds": est_sec,
                "within_budget": actual_words <= max_w,
            }
        )

    qa_prompts = _generate_judge_qa_prompts(
        tech_stack=tech_stack,
        business_impact=metrics_impact,
        differentiator=differentiator,
    )

    deck_result = {
        "project_title": project_title[:120],
        "hackathon_name": hackathon_name,
        "duration_preset": preset_key,
        "duration_label": preset["label"],
        "total_time_budget_seconds": preset["total_seconds"],
        "total_script_words": total_script_words,
        "tech_stack": tech_stack,
        "slides": slides,
        "judge_qa_prompts": qa_prompts,
    }
    deck_result["markdown_script"] = render_hackathon_deck_markdown(deck_result)
    return deck_result


def render_hackathon_deck_markdown(deck: Dict[str, Any]) -> str:
    lines: List[str] = [
        f"# 6-Slide Hackathon & Case-Study Pitch Deck — {deck['project_title']}",
        "",
        f"- **Competition / Event:** {deck['hackathon_name']}",
        f"- **Pitch Format:** {deck['duration_label']}",
        f"- **Tech Stack:** {deck['tech_stack']}",
        f"- **Total Spoken Script:** {deck['total_script_words']} words (~{deck['total_time_budget_seconds']}s budget)",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        "## Slide-by-Slide Outline & Speaker Scripts",
        "",
    ]

    for sl in deck["slides"]:
        lines.extend(
            [
                f"### Slide {sl['slide_number']}: {sl['title']} ({sl['time_budget_seconds']}s | {sl['actual_words']}/{sl['word_budget']} words)",
                f"- **Recommended Visual Layout:** {sl['visual_layout']}",
                "- **On-Slide Bullet Points:**",
            ]
        )
        for b in sl["on_slide_bullets"]:
            lines.append(f"  - {b}")
        lines.extend(
            [
                "- **Speaker Script:**",
                f"  > {sl['speaker_script']}",
                "",
            ]
        )

    lines.extend(["## Anticipated Judge Q&A Prompts", ""])
    for idx, qa in enumerate(deck.get("judge_qa_prompts", []), start=1):
        lines.append(f"### Q{idx}. [{qa['category']}] {qa['question']}")
        lines.append(f"- **Recommended Answer Angle:** {qa['suggested_angle']}")
        lines.append("")

    return "\n".join(lines)
