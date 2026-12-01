import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from config import Config
from utils.gemini import generate_structured_json

logger = logging.getLogger(__name__)

DOMAIN_PROFILES: Dict[str, Dict[str, Any]] = {
    "general_sde": {
        "label": "Software Engineering (Full-Stack / General)",
        "action_verbs": ["Engineered", "Architected", "Implemented", "Optimized", "Streamlined", "Refactored"],
        "metric_prompts": [
            "[X% latency reduction]",
            "[N+ active users]",
            "[X% test coverage increase]",
            "[N hours/week saved]",
        ],
    },
    "backend_systems": {
        "label": "Backend & Distributed Systems",
        "action_verbs": ["Architected", "Scaled", "Optimized", "Automated", "Hardened", "Orchestrated"],
        "metric_prompts": [
            "[X% p95 latency reduction]",
            "[N req/sec throughput]",
            "[X% database query speedup]",
            "[99.X% uptime]",
        ],
    },
    "frontend_ui": {
        "label": "Frontend & Web Performance",
        "action_verbs": ["Crafted", "Revamped", "Accelerated", "Modularized", "Standardized", "Delivered"],
        "metric_prompts": [
            "[X% faster page load]",
            "[Lighthouse score from X to Y]",
            "[X% bundle size reduction]",
            "[N+ reusable components]",
        ],
    },
    "ai_ml": {
        "label": "AI, Machine Learning & NLP",
        "action_verbs": ["Trained", "Fine-Tuned", "Evaluated", "Deployed", "Benchmarked", "Reduced"],
        "metric_prompts": [
            "[X% F1 / accuracy gain]",
            "[X% false-positive reduction]",
            "[Xms inference latency]",
            "[N+ documents/samples processed]",
        ],
    },
    "data_analytics": {
        "label": "Data Analytics & Engineering",
        "action_verbs": ["Synthesized", "Automated", "Modeled", "Consolidated", "Uncovered", "Transformed"],
        "metric_prompts": [
            "[N+ records/day processed]",
            "[X% reporting time saved]",
            "[X% forecast accuracy improvement]",
            "[N+ KPI dashboards]",
        ],
    },
}

WEAK_PHRASE_PATTERNS: List[tuple[re.Pattern, str, str]] = [
    (
        re.compile(r"^(?:i\s+)?worked\s+on\b", re.IGNORECASE),
        "Worked on",
        "Vague opener that hides your specific technical ownership.",
    ),
    (
        re.compile(r"^(?:i\s+)?helped\s+(?:with|in|to)\b", re.IGNORECASE),
        "Helped with",
        "Passive phrasing that downplays your direct engineering contribution.",
    ),
    (
        re.compile(r"^(?:i\s+)?was\s+responsible\s+for\b", re.IGNORECASE),
        "Was responsible for",
        "Job-description filler; replace with a direct execution verb.",
    ),
    (
        re.compile(r"^(?:i\s+)?assisted\s+(?:with|in)\b", re.IGNORECASE),
        "Assisted in",
        "Subordinate phrasing; specify the exact module or workflow you built.",
    ),
    (
        re.compile(r"^(?:i\s+)?participated\s+in\b", re.IGNORECASE),
        "Participated in",
        "Describes attendance rather than deliverable output.",
    ),
    (
        re.compile(r"^(?:i\s+)?made\b", re.IGNORECASE),
        "Made",
        "Informal verb; replace with Engineered, Built, or Developed.",
    ),
    (
        re.compile(r"^(?:i\s+)?did\b", re.IGNORECASE),
        "Did",
        "Generic verb lacking technical specificity.",
    ),
    (
        re.compile(r"\bvarious\b|\bmultiple\b|\bsome\b|\bstuff\b|\bthings\b", re.IGNORECASE),
        "Vague quantifier (various/multiple/some)",
        "Replace vague words with concrete scope or a bracketed count prompt.",
    ),
]

EXISTING_METRIC_RE = re.compile(
    r"(\b\d+(?:\.\d+)?\s*%|\b\d+(?:,\d{3})*(?:\.\d+)?\s*(?:x|ms|s|sec|seconds|mins|minutes|hours|hrs|days|users|requests|req/s|qps|rps|records|rows|mb|gb|tb|kb|lakh|lakhs|crore|crores|k|m)\b|\$\s*\d+|\₹\s*\d+)",
    re.IGNORECASE,
)


class BulletRewriterError(Exception):
    """Raised when bullet rewriter inputs are invalid."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _extract_numbers(text: str) -> List[str]:
    return re.findall(r"\b\d+(?:\.\d+)?\b", text or "")


def _contains_invented_numbers(original_bullet: str, candidate_rewrite: str) -> bool:
    """
    Ensures the AI rewriter NEVER fabricates numbers that were not present in
    the student's original bullet (bracketed placeholders like [X%] have no digits).
    """
    orig_nums = set(_extract_numbers(original_bullet))
    new_nums = set(_extract_numbers(candidate_rewrite))
    return not new_nums.issubset(orig_nums)


def analyze_bullet_weaknesses(bullet: str) -> Dict[str, Any]:
    clean = (bullet or "").strip().lstrip("-•* ").strip()
    flags: List[Dict[str, str]] = []

    for pattern, label, explanation in WEAK_PHRASE_PATTERNS:
        if pattern.search(clean):
            flags.append({"phrase": label, "reason": explanation})

    has_metric = bool(EXISTING_METRIC_RE.search(clean))
    if not has_metric:
        flags.append(
            {
                "phrase": "Missing quantified impact",
                "reason": "No measurable outcome detected; added a bracketed metric prompt so you can fill in real numbers.",
            }
        )

    words = clean.split()
    if len(words) < 7:
        flags.append(
            {
                "phrase": "Too brief (< 7 words)",
                "reason": "Expand with the technology used, action taken, and measurable outcome.",
            }
        )

    return {
        "is_weak": len(flags) > 0,
        "has_existing_metric": has_metric,
        "flags": flags,
    }


def _rewrite_single_bullet_deterministic(
    bullet: str,
    domain_key: str,
    index: int = 0,
) -> Dict[str, Any]:
    clean = (bullet or "").strip().lstrip("-•* ").strip()
    profile = DOMAIN_PROFILES.get(domain_key, DOMAIN_PROFILES["general_sde"])
    verbs: List[str] = profile["action_verbs"]
    metric_prompts: List[str] = profile["metric_prompts"]

    diagnostics = analyze_bullet_weaknesses(clean)
    chosen_verb = verbs[index % len(verbs)]
    chosen_metric = metric_prompts[index % len(metric_prompts)]

    core_clause = clean
    replaced_weak_opener = False
    for pattern, _, _ in WEAK_PHRASE_PATTERNS[:7]:
        if pattern.search(core_clause):
            core_clause = pattern.sub("", core_clause).strip(" ,:-")
            replaced_weak_opener = True
            break

    if not replaced_weak_opener and core_clause:
        first_word = core_clause.split()[0].lower()
        if first_word in {"built", "created", "developed", "used", "wrote", "handled", "managed"}:
            core_clause = " ".join(core_clause.split()[1:]).strip(" ,:-")

    if not core_clause:
        core_clause = clean

    # Capitalize cleanly after verb insertion without breaking acronyms
    if len(core_clause) > 1 and core_clause[0].isupper() and core_clause[1].islower():
        core_clause = core_clause[0].lower() + core_clause[1:]

    core_clause = core_clause.rstrip(".")
    if diagnostics["has_existing_metric"]:
        rewritten = f"{chosen_verb} {core_clause}."
    else:
        rewritten = f"{chosen_verb} {core_clause}, achieving {chosen_metric}."

    return {
        "original": clean,
        "rewritten": rewritten,
        "suggested_verbs": verbs,
        "selected_verb": chosen_verb,
        "inserted_metric_prompt": "" if diagnostics["has_existing_metric"] else chosen_metric,
        "diagnostics": diagnostics,
        "source": "deterministic",
    }


def rewrite_resume_bullets(
    raw_bullets: Any,
    domain: str = "general_sde",
    use_ai: bool = True,
) -> Dict[str, Any]:
    """
    Rewrites one or more resume bullets using a deterministic + AI hybrid pipeline:
      1. Flags weak/passive phrasing and missing metrics.
      2. Suggests strong domain-specific action verbs.
      3. Inserts bracketed metric prompts (e.g. `[X% latency reduction]`) rather than
         fabricating numbers—and automatically rejects/falls back if an LLM invents digits.
    """
    clean_domain = (domain or "general_sde").strip().lower()
    if clean_domain not in DOMAIN_PROFILES:
        raise BulletRewriterError(
            f"Unsupported domain '{domain}'. Valid options: {', '.join(DOMAIN_PROFILES.keys())}."
        )

    if isinstance(raw_bullets, list):
        bullets = [str(b).strip().lstrip("-•* ").strip() for b in raw_bullets if str(b).strip()]
    elif isinstance(raw_bullets, str):
        bullets = [
            line.strip().lstrip("-•* ").strip()
            for line in raw_bullets.splitlines()
            if line.strip().lstrip("-•* ").strip()
        ]
    else:
        bullets = []

    if not bullets:
        raise BulletRewriterError("Please enter at least one resume bullet point to rewrite.")

    if len(bullets) > 12:
        raise BulletRewriterError("Please submit at most 12 bullet points per batch.")

    profile = DOMAIN_PROFILES[clean_domain]
    deterministic_results = [
        _rewrite_single_bullet_deterministic(b, clean_domain, idx)
        for idx, b in enumerate(bullets)
    ]

    api_key = (os.getenv("GEMINI_API_KEY") or getattr(Config, "GEMINI_API_KEY", "")).strip()
    if use_ai and api_key:
        prompt = f"""
You are a technical resume editor for campus placements.
Rewrite each bullet point below for the domain "{profile['label']}".

STRICT INTEGRITY RULES:
1. Start every bullet with a strong action verb (such as {', '.join(profile['action_verbs'])}).
2. NEVER invent, guess, or fabricate any numbers, percentages, user counts, or dollar figures not explicitly in the original bullet.
3. If an original bullet lacks quantified impact, insert a clear bracketed metric placeholder like [X% latency reduction], [N+ users], or [X hours saved] so the student can fill in their real figure.

Input Bullets (JSON array):
{json.dumps(bullets, ensure_ascii=False)}

Return ONLY valid JSON matching this exact schema:
{{
  "rewrites": [
    {{
      "original": "exact input bullet",
      "rewritten": "improved bullet with strong action verb and bracketed metric placeholder if unquantified"
    }}
  ]
}}
""".strip()
        try:
            ai_raw = generate_structured_json(
                prompt=prompt,
                model=getattr(Config, "GEMINI_MODEL", "gemini-2.5-flash"),
            )
            if isinstance(ai_raw, str):
                ai_raw = json.loads(ai_raw)

            ai_list = ai_raw.get("rewrites") if isinstance(ai_raw, dict) else None
            if isinstance(ai_list, list) and len(ai_list) == len(deterministic_results):
                for idx, ai_item in enumerate(ai_list):
                    if not isinstance(ai_item, dict):
                        continue
                    candidate = str(ai_item.get("rewritten") or "").strip()
                    orig = deterministic_results[idx]["original"]
                    if candidate and not _contains_invented_numbers(orig, candidate):
                        deterministic_results[idx]["rewritten"] = candidate
                        deterministic_results[idx]["source"] = "ai_verified"
                    else:
                        logger.warning(
                            "Rejected AI rewrite containing unverified digits; kept deterministic bracketed rewrite."
                        )
        except Exception as exc:
            logger.warning(
                "Gemini bullet rewrite failed (%s); using deterministic rewriter output.",
                type(exc).__name__,
            )

    weak_count = sum(1 for item in deterministic_results if item["diagnostics"]["is_weak"])
    return {
        "domain": clean_domain,
        "domain_label": profile["label"],
        "suggested_verbs": profile["action_verbs"],
        "metric_prompt_examples": profile["metric_prompts"],
        "total_bullets": len(deterministic_results),
        "weak_bullets_flagged": weak_count,
        "results": deterministic_results,
    }