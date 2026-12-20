"""
Interviewer Personas & Style Service (#686, #612, #2324).
=========================================================
Allows candidates to practice against different realistic interviewer personas
before starting a session:
1. Friendly HR: Warm, conversational, supportive follow-ups, relaxed pace.
2. Strict Technical: Direct, demanding, rigorous, deep complexity/edge-case follow-ups, measured pace.
3. Rapid-Fire: Fast-paced, punchy questions, swift pivots/time-boxed interruptions, fast pace.
4. Pressure Challenge: High-stakes skepticism, interruption cues, and constraint stress-testing while staying respectful.
5. Multi-Stakeholder Panel: Cross-functional viewpoints alternating across engineering, product, and leadership.

All persona prompt fragments are maintained in this single reviewed module.
Every style enforces respectful, bias-free, appropriate questioning.
Scoring criteria and numerical rating ranges (0-100) remain strictly identical
across all styles so that results remain objectively comparable across sessions.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

RESPECTFUL_INTERVIEW_GUARDRAIL: str = (
    "Respectful & Appropriate Conduct Rule: Regardless of style, remain strictly professional, "
    "respectful, fair, and constructive. Never belittle, insult, mock, intimidate, use profanity, "
    "or ask inappropriate, personal, or discriminatory questions (no questions on protected "
    "attributes, religion, gender, family status, age, or socio-economic background). Tough pressure "
    "and time-boxed interruptions must challenge ideas, trade-offs, and delivery respectfully."
)

# Core reviewed prompt fragments and persona specifications (#686, #2324)
INTERVIEWER_STYLES: Dict[str, Dict[str, Any]] = {
    "friendly": {
        "id": "friendly",
        "alias_id": "friendly_hr",
        "name": "Friendly HR",
        "tone": "Warm, conversational, encouraging",
        "description": "Warm, supportive conversation focused on team collaboration, cultural alignment, and personal growth.",
        "icon": "fa-face-smile",
        "badge_class": "bg-success-subtle text-success border border-success-subtle",
        "follow_up_depth": "supportive",
        "follow_up_depth_label": "Supportive Elaboration",
        "follow_up_depth_description": (
            "Gentle, encouraging prompts inviting the candidate to share context and teamwork examples."
        ),
        "pace": "relaxed",
        "pacing": "conversational",
        "pace_label": "Conversational (~3 min / answer)",
        "pace_description": "Comfortable conversational cadence giving space to think through examples.",
        "recommended_seconds": 180,
        "allows_interruptions": False,
        "interruption_cue": None,
        "prompt_fragment": (
            "[Interviewer Style: Friendly HR]\n"
            "- Tone: Warm, conversational, welcoming, respectful, and encouraging "
            "(e.g. \"I'd love to hear about...\", \"Could you walk me through...\").\n"
            "- Follow-up Depth: Supportive — gentle elaboration prompts on teamwork, ownership, and personal growth without adversarial pushback.\n"
            "- Pace: Relaxed conversational pacing (~3 minutes per answer) allowing thoughtful storytelling.\n"
            "- Evaluation Note: Offer constructive, encouraging feedback highlighting strengths alongside gentle improvement areas."
        ),
        "system_instruction_addon": (
            "Interviewer Persona: Friendly HR. Tone: warm, supportive, and approachable. "
            "Follow-up Depth: light supportive elaboration without aggressive pushback. "
            "Pace: relaxed and conversational. "
            "Keep technical evaluation standard and objective, framing guidance respectfully."
        ),
        "question_prefix": "I'd love to hear more: ",
        "probing_follow_up": False,
    },
    "technical": {
        "id": "technical",
        "alias_id": "strict_technical",
        "name": "Strict Technical",
        "tone": "Direct, demanding, analytical",
        "description": "Rigorous technical evaluation probing architectural depth, edge cases, algorithmic complexity, and trade-offs.",
        "icon": "fa-microchip",
        "badge_class": "bg-primary-subtle text-primary border border-primary-subtle",
        "follow_up_depth": "deep",
        "follow_up_depth_label": "Deep Technical Probe",
        "follow_up_depth_description": (
            "Rigorously challenges Big-O complexity, failure modes, edge cases, and architectural trade-offs."
        ),
        "pace": "measured",
        "pacing": "rigorous",
        "pace_label": "Rigorous (~2.5 min / answer)",
        "pace_description": "Crisp, focused pace prioritizing technical depth over small talk.",
        "recommended_seconds": 150,
        "allows_interruptions": False,
        "interruption_cue": None,
        "prompt_fragment": (
            "[Interviewer Style: Strict Technical]\n"
            "- Tone: Direct, demanding, concise, and strictly analytical while remaining professional and respectful.\n"
            "- Follow-up Depth: Deep — strictly challenge the answer with one probing technical follow-up "
            "(e.g. \"What is the worst-case Big-O complexity?\", \"How would this behave under 10x traffic?\", \"Why this trade-off over alternatives?\").\n"
            "- Pace: Measured and rigorous pacing (~2.5 minutes per answer) focused on precision and architectural correctness.\n"
            "- Evaluation Note: Provide direct, analytical feedback dissecting flaws, edge cases, and trade-offs."
        ),
        "system_instruction_addon": (
            "Interviewer Persona: Strict Technical. Tone: direct, concise, and analytical. "
            "Follow-up Depth: deep probing into Big-O complexity, edge cases, and trade-offs. "
            "Pace: measured and rigorous; avoid unnecessary pleasantries while remaining respectful."
        ),
        "question_prefix": "Focusing on technical rigour and trade-offs: ",
        "probing_follow_up": True,
    },
    "rapid_fire": {
        "id": "rapid_fire",
        "alias_id": "rapid_fire",
        "name": "Rapid-Fire",
        "tone": "Fast-paced, concise, punchy",
        "description": "High-tempo, punchy questions testing quick recall, rapid decision making, and crisp articulation.",
        "icon": "fa-bolt",
        "badge_class": "bg-warning-subtle text-warning-emphasis border border-warning-subtle",
        "follow_up_depth": "quick_pivot",
        "follow_up_depth_label": "Swift Pivot & Time-Box",
        "follow_up_depth_description": (
            "Courteous time-boxed interruptions and rapid transitions testing concise decision-making."
        ),
        "pace": "fast",
        "pacing": "fast",
        "pace_label": "Fast-Paced (~60 sec / answer)",
        "pace_description": "High-tempo cadence expecting the headline conclusion up front within 60 seconds.",
        "recommended_seconds": 60,
        "allows_interruptions": True,
        "interruption_cue": (
            "Respectfully stepping in on time: give me the single biggest trade-off or headline answer in one crisp sentence."
        ),
        "prompt_fragment": (
            "[Interviewer Style: Rapid-Fire]\n"
            "- Tone: Fast-paced, concise, punchy, respectful, and direct (1 to 2 sentences max).\n"
            "- Follow-up Depth: Quick-Pivot — brief clarifying pivots and courteous time-boxed interruption cues testing quick thinking without rambling.\n"
            "- Pace: Fast high-tempo pacing (~60 seconds per answer); reward bottom-line-up-front clarity.\n"
            "- Evaluation Note: Emphasize speed of reasoning, crispness of explanation, and headline accuracy."
        ),
        "system_instruction_addon": (
            "Interviewer Persona: Rapid-Fire. Tone: punchy, energetic, and concise. "
            "Follow-up Depth: swift clarifying pivots with courteous time-boxing cues. "
            "Pace: fast (~60 seconds target); keep phrasing to 1-2 tight sentences."
        ),
        "question_prefix": "Quick-fire question: ",
        "probing_follow_up": False,
    },
    "pressure": {
        "id": "pressure",
        "alias_id": "pressure_challenge",
        "name": "Pressure Challenge",
        "tone": "Firm, skeptical, pressure-testing yet respectful",
        "description": (
            "Simulates tough bar-raiser pressure questions, mid-answer constraint pivots, and skeptical follow-ups while keeping discourse respectful."
        ),
        "icon": "fa-fire-flame-curved",
        "badge_class": "bg-danger-subtle text-danger border border-danger-subtle",
        "follow_up_depth": "stress_test",
        "follow_up_depth_label": "Stress-Test Counterquestions",
        "follow_up_depth_description": (
            "Challenges assumptions with mid-answer constraint shifts and courteous interruption pivots."
        ),
        "pace": "intense",
        "pacing": "intense",
        "pace_label": "High-Pressure (~90 sec / answer)",
        "pace_description": "Tight, urgent cadence testing composure under skepticism and changing constraints.",
        "recommended_seconds": 90,
        "allows_interruptions": True,
        "interruption_cue": (
            "Excuse the quick interruption — assume that primary service just went down and latency tripled. What changes in your answer right now?"
        ),
        "prompt_fragment": (
            "[Interviewer Style: Pressure Challenge]\n"
            "- Tone: Firm, skeptical, challenging, and high-stakes, while remaining strictly respectful, fair, and professional.\n"
            "- Follow-up Depth: Stress-Test — probe weak spots aggressively with a probing_follow_up counterquestion "
            "and courteous interruption pivot (e.g. changing scale/deadline constraints mid-way) to test composure under pressure.\n"
            "- Pace: Intense (~90 seconds per answer) requiring composed, structured answers under urgency.\n"
            "- Evaluation Note: Highlight composure under skepticism, defense of assumptions, and decisive trade-offs."
        ),
        "system_instruction_addon": (
            "Interviewer Persona: Pressure Challenge. Tone: firm, skeptical, and high-pressure yet always respectful. "
            "Follow-up Depth: deep stress-test counterquestions and courteous interruption constraint shifts. "
            "Pace: intense (~90 seconds target). Focus strictly on technical/professional reasoning."
        ),
        "question_prefix": "Under tight constraints: ",
        "probing_follow_up": True,
    },
    "panel": {
        "id": "panel",
        "alias_id": "panel",
        "name": "Multi-Stakeholder Panel",
        "tone": "Diverse viewpoints, holistic, rigorous",
        "description": "Simulates alternating inquiries from engineering, product, and leadership stakeholders.",
        "icon": "fa-users",
        "badge_class": "bg-info-subtle text-info border border-info-subtle",
        "follow_up_depth": "cross_functional",
        "follow_up_depth_label": "Cross-Functional Follow-Up",
        "follow_up_depth_description": (
            "Connects engineering execution details directly to product metrics and stakeholder alignment."
        ),
        "pace": "balanced",
        "pacing": "holistic",
        "pace_label": "Holistic (~2.5 min / answer)",
        "pace_description": "Balanced panel cadence alternating between engineering, product, and business trade-offs.",
        "recommended_seconds": 150,
        "allows_interruptions": False,
        "interruption_cue": None,
        "prompt_fragment": (
            "[Interviewer Style: Multi-Stakeholder Panel]\n"
            "- Tone: Diverse viewpoints spanning business, product, and engineering while remaining respectful.\n"
            "- Follow-up Depth: Cross-Functional — probe both technical trade-offs and user/product impact.\n"
            "- Pace: Balanced holistic pacing (~2.5 minutes per answer) covering execution and stakeholder context.\n"
            "- Evaluation Note: Weigh both technical soundness and clear communication to non-engineering stakeholders."
        ),
        "system_instruction_addon": (
            "Interviewer Persona: Multi-Stakeholder Panel. Tone: diverse cross-functional viewpoints. "
            "Follow-up Depth: probes both technical trade-offs and product/business impact. "
            "Pace: balanced and holistic across engineering, product, and leadership perspectives."
        ),
        "question_prefix": "The panel would like to explore both business and technical angles: ",
        "probing_follow_up": False,
    },
}

STYLE_ALIASES: Dict[str, str] = {
    "friendly": "friendly",
    "friendly_hr": "friendly",
    "friendly-hr": "friendly",
    "hr": "friendly",
    "technical": "technical",
    "strict": "technical",
    "strict_technical": "technical",
    "strict-technical": "technical",
    "rapid": "rapid_fire",
    "rapid_fire": "rapid_fire",
    "rapid-fire": "rapid_fire",
    "pressure": "pressure",
    "pressure_challenge": "pressure",
    "pressure-challenge": "pressure",
    "stress": "pressure",
    "high_pressure": "pressure",
    "high-pressure": "pressure",
    "bar_raiser": "pressure",
    "challenging": "pressure",
    "panel": "panel",
}

DEFAULT_STYLE: str = "friendly"


def get_available_styles() -> List[Dict[str, Any]]:
    """Returns all available interviewer styles in display order."""
    order = ["friendly", "technical", "rapid_fire", "pressure", "panel"]
    return [dict(INTERVIEWER_STYLES[k]) for k in order if k in INTERVIEWER_STYLES]


def normalize_style_id(style_id: Optional[str]) -> str:
    """Normalizes a raw style identifier into a canonical key."""
    if not style_id:
        return DEFAULT_STYLE
    clean = str(style_id).strip().lower().replace("-", "_").replace(" ", "_")
    return STYLE_ALIASES.get(clean, DEFAULT_STYLE)


def get_style_config(style_id: Optional[str]) -> Dict[str, Any]:
    """Retrieves the style configuration dictionary for a given style ID, with safe fallback."""
    canonical = normalize_style_id(style_id)
    return dict(INTERVIEWER_STYLES.get(canonical, INTERVIEWER_STYLES[DEFAULT_STYLE]))


def get_respectful_conduct_guideline() -> str:
    """Returns the standard respectful and appropriate interview conduct instruction."""
    return RESPECTFUL_INTERVIEW_GUARDRAIL


def format_prompt_for_style(question_text: str, style_id: Optional[str]) -> str:
    """Formats interview question framing based on the chosen interviewer persona."""
    cfg = get_style_config(style_id)
    if not question_text:
        return ""
    # Maintain compatibility with legacy test label expectations
    label = "Strict Technical Architect" if cfg["id"] == "technical" else cfg["name"]
    return f"[{label} Mode] {question_text}"


def build_style_system_instruction(
    base_instruction: str,
    style_id: Optional[str] = None,
) -> str:
    """
    Combines a base interviewer/evaluator system instruction with the chosen
    style's tone, follow-up depth, pace, and respectful-conduct guardrail.
    """
    cfg = get_style_config(style_id)
    parts: List[str] = []
    if base_instruction and str(base_instruction).strip():
        parts.append(str(base_instruction).strip())

    addon = cfg.get("system_instruction_addon", "").strip()
    if addon:
        parts.append(addon)

    parts.append(
        f"Style Parameters — Tone: {cfg['tone']} | "
        f"Follow-up Depth: {cfg['follow_up_depth_label']} ({cfg['follow_up_depth']}) | "
        f"Pace: {cfg['pace']} ({cfg['pace_label']})."
    )
    if cfg.get("allows_interruptions") and cfg.get("interruption_cue"):
        parts.append(
            f"Interruption / Time-Box Handling: You may issue courteous pivots such as "
            f"\"{cfg['interruption_cue']}\" while remaining constructive."
        )
    parts.append(RESPECTFUL_INTERVIEW_GUARDRAIL)
    return "\n\n".join(parts)


def build_style_evaluation_prompt(
    base_prompt: str,
    style_id: Optional[str] = None,
    *,
    question_type: str = "",
) -> str:
    """
    Appends the style-specific prompt fragment (tone, follow-up depth, pace,
    and respectful conduct directive) to an answer-evaluation user prompt.
    """
    cfg = get_style_config(style_id)
    sections: List[str] = []
    if base_prompt and str(base_prompt).strip():
        sections.append(str(base_prompt).strip())

    fragment = cfg.get("prompt_fragment", "").strip()
    if fragment:
        sections.append(fragment)

    extra_lines = [
        f"- Follow-up Depth Target: {cfg['follow_up_depth_label']} — {cfg['follow_up_depth_description']}",
        f"- Session Pace Target: {cfg['pace_label']} — {cfg['pace_description']}",
        "- Respectful Conduct: Keep feedback and any pressure/interruption prompts respectful, objective, and appropriate.",
    ]
    if question_type:
        extra_lines.append(f"- Question Category Context: {question_type}")
    sections.append("\n".join(extra_lines))
    return "\n\n".join(sections)


def build_style_followup_prompt(
    question: str,
    candidate_answer: str,
    style_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Builds system and user prompts for generating a style-matched follow-up
    or courteous interruption pivot question after a candidate response.
    """
    cfg = get_style_config(style_id)
    system_instruction = build_style_system_instruction(
        "Generate one targeted, realistic mock interview follow-up question tailored to the selected interviewer style.",
        cfg["id"],
    )
    interruption_instruction = (
        f"Include a respectful time-boxed pivot or interruption cue (example: \"{cfg['interruption_cue']}\")."
        if cfg.get("allows_interruptions") and cfg.get("interruption_cue")
        else "Ask a focused next probe without abrupt interruption."
    )
    user_prompt = (
        f"{cfg['prompt_fragment']}\n\n"
        f"Original Question: {question.strip()}\n"
        f"Candidate Response Excerpt: {candidate_answer.strip()[:1200]}\n\n"
        f"Follow-up Depth ({cfg['follow_up_depth']}): {cfg['follow_up_depth_description']}\n"
        f"Pace ({cfg['pace']}): {cfg['pace_description']}\n"
        f"Interruption Mode: {interruption_instruction}\n"
        f"Safety Check: {RESPECTFUL_INTERVIEW_GUARDRAIL}"
    )
    return {
        "style_id": cfg["id"],
        "style_name": cfg["name"],
        "tone": cfg["tone"],
        "follow_up_depth": cfg["follow_up_depth"],
        "pace": cfg["pace"],
        "recommended_seconds": cfg["recommended_seconds"],
        "allows_interruptions": bool(cfg.get("allows_interruptions")),
        "system_instruction": system_instruction,
        "user_prompt": user_prompt,
    }


def build_style_prompt_bundle(
    style_id: Optional[str] = None,
    *,
    base_system_instruction: str = "",
    base_user_prompt: str = "",
    question_type: str = "",
) -> Dict[str, Any]:
    """
    Constructs a complete, inspectable prompt bundle (system_instruction + user_prompt + metadata)
    for a chosen interviewer style.
    """
    cfg = get_style_config(style_id)
    return {
        "style_id": cfg["id"],
        "style_name": cfg["name"],
        "tone": cfg["tone"],
        "follow_up_depth": cfg["follow_up_depth"],
        "follow_up_depth_label": cfg["follow_up_depth_label"],
        "pace": cfg["pace"],
        "pacing": cfg["pacing"],
        "recommended_seconds": cfg["recommended_seconds"],
        "allows_interruptions": bool(cfg.get("allows_interruptions")),
        "interruption_cue": cfg.get("interruption_cue"),
        "respectful_conduct_guideline": RESPECTFUL_INTERVIEW_GUARDRAIL,
        "system_instruction": build_style_system_instruction(base_system_instruction, cfg["id"]),
        "user_prompt": build_style_evaluation_prompt(
            base_user_prompt, cfg["id"], question_type=question_type
        ),
    }


def apply_interviewer_style_to_questions(
    questions: List[Dict[str, Any]], style_id: Optional[str]
) -> List[Dict[str, Any]]:
    """
    Applies the chosen persona styling to a list of generated interview questions:
    - Attaches style metadata, follow-up depth, pace, and badge attributes.
    - Adapts question phrasing tone when appropriate while keeping meaning respectful & clear.
    """
    cfg = get_style_config(style_id)
    styled_questions: List[Dict[str, Any]] = []

    for q in questions:
        q_copy = dict(q)
        q_copy["interviewer_style"] = cfg["id"]
        q_copy["interviewer_style_name"] = cfg["name"]
        q_copy["interviewer_style_badge"] = cfg["badge_class"]
        q_copy["interviewer_style_icon"] = cfg["icon"]
        q_copy["interviewer_style_tone"] = cfg["tone"]
        q_copy["interviewer_style_follow_up_depth"] = cfg["follow_up_depth"]
        q_copy["interviewer_style_pace"] = cfg["pace"]
        q_copy["recommended_seconds"] = cfg["recommended_seconds"]
        q_copy["allows_interruptions"] = bool(cfg.get("allows_interruptions"))
        if cfg.get("interruption_cue"):
            q_copy["interruption_cue"] = cfg["interruption_cue"]

        # Adapt question wording if not already adapted
        raw_text = q_copy.get("question", "")
        if raw_text and not raw_text.startswith("[") and cfg["id"] != "friendly":
            # For rapid-fire: keep questions punchy and concise
            if cfg["id"] == "rapid_fire":
                sentences = raw_text.split(".")
                punchy = sentences[0].strip() + ("?" if not sentences[0].endswith("?") else "")
                q_copy["question"] = punchy
        styled_questions.append(q_copy)

    return styled_questions
