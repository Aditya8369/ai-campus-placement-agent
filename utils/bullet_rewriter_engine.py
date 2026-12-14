import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

LATENCY_METRIC_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:ms|millisecond|milliseconds|sec|secs|second|seconds|s|rtt|p95|p99|latency)\b",
    re.IGNORECASE,
)

SCALE_METRIC_RE = re.compile(
    r"\b\d+(?:,\d{3})*(?:\.\d+)?\+?\s*(?:users|students|requests|req/s|rps|qps|records|rows|mb|gb|tb|concurrent|nodes|events|daily|monthly|k|m)\b",
    re.IGNORECASE,
)

ACCURACY_IMPROVEMENT_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*%|\b\d+(?:\.\d+)?x\b|\bf1[- ]?score\b|\baccuracy\b|\bprecision\b|\brecall\b|\bcoverage\b|\buptime\b)",
    re.IGNORECASE,
)

TECH_EXTRACT_RE = re.compile(
    r"\b(?:Python|Java|C\+\+|TypeScript|JavaScript|Go|Rust|SQL|PostgreSQL|MySQL|SQLite|MongoDB|Redis|React|Next\.js|Angular|Node\.js|Flask|FastAPI|Django|Spring Boot|Docker|Kubernetes|AWS|GCP|Azure|GitHub Actions|Pytest|Kafka|GraphQL|REST|scikit-learn|TensorFlow|PyTorch|Pandas)\b",
    re.IGNORECASE,
)


class BulletRewriterError(Exception):
    """Raised when resume bullet rewriter inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_action_verb_bank(bank_path: Optional[str] = None) -> Dict[str, Any]:
    path = bank_path or os.path.join("data", "resume_action_verbs.json")
    if not os.path.exists(path):
        raise BulletRewriterError(
            f"Resume action-verb bank not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _extract_core_subject(bullet_text: str, matched_weak_phrase: Optional[str]) -> str:
    cleaned = bullet_text.lstrip("-•*0123456789.) ").strip().rstrip(".")
    if matched_weak_phrase:
        pattern = re.compile(rf"^{re.escape(matched_weak_phrase)}\b", re.IGNORECASE)
        remainder = pattern.sub("", cleaned).strip()
        if remainder:
            return remainder
    tokens = cleaned.split()
    if len(tokens) > 1:
        return " ".join(tokens[1:])
    return cleaned or "backend service module"


def analyze_single_resume_bullet(
    raw_bullet: str,
    domain_focus: str = "architecture_systems",
    bank: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Deterministically audits a single resume bullet point for:
      1. Weak/passive opening verbs (e.g., 'worked on', 'helped with', 'responsible for')
      2. Quantified engineering metrics across Latency, Scale/Throughput, and Accuracy/Efficiency
      3. Bullet conciseness (10–28 words ideal)
      4. Generates tailored XYZ-formula rewrite templates (`Accomplished [X] as measured by [Y], by doing [Z]`)
    """
    verb_bank = bank or load_action_verb_bank()
    weak_openers: Dict[str, List[str]] = verb_bank.get("weak_openers", {})
    categories: Dict[str, Dict[str, Any]] = verb_bank.get("verb_categories", {})
    xyz_templates: List[Dict[str, str]] = verb_bank.get("xyz_templates", [])

    clean_domain = (domain_focus or "architecture_systems").strip().lower()
    if clean_domain not in categories:
        clean_domain = "architecture_systems"

    cleaned = raw_bullet.lstrip("-•* ").strip()
    lowered = cleaned.lower()
    words = [w for w in cleaned.split() if w]
    word_count = len(words)

    # 1. Check weak openers
    detected_weak_phrase: Optional[str] = None
    suggested_verbs: List[str] = list(categories[clean_domain]["verbs"][:4])

    for weak_phrase in sorted(weak_openers.keys(), key=len, reverse=True):
        if re.match(rf"^{re.escape(weak_phrase)}\b", lowered):
            detected_weak_phrase = weak_phrase
            suggested_verbs = weak_openers[weak_phrase]
            break

    has_strong_opener = detected_weak_phrase is None and word_count > 0

    # 2. Check quantified metric dimensions (Latency, Scale, Accuracy/Improvement)
    has_latency_metric = bool(LATENCY_METRIC_RE.search(cleaned))
    has_scale_metric = bool(SCALE_METRIC_RE.search(cleaned))
    has_accuracy_metric = bool(ACCURACY_IMPROVEMENT_RE.search(cleaned))
    any_quantified_metric = has_latency_metric or has_scale_metric or has_accuracy_metric

    missing_metric_prompts: List[str] = []
    if not has_latency_metric:
        missing_metric_prompts.append(
            "Latency / Speed: Add execution or response time impact (e.g., 'reduced p95 API latency from 320ms to 85ms' or 'cut build time by 45%')."
        )
    if not has_scale_metric:
        missing_metric_prompts.append(
            "Scale / Volume: Quantify user, traffic, or dataset volume (e.g., 'across 50,000+ records', '1,000+ active users', or '500 req/sec')."
        )
    if not has_accuracy_metric:
        missing_metric_prompts.append(
            "Accuracy / Reliability: Specify percentage improvement, test coverage, or uptime (e.g., 'improved F1-score by 14%' or '96% unit test coverage')."
        )

    # 3. Compute Impact Score (0-100)
    score = 20
    if has_strong_opener:
        score += 25
    if any_quantified_metric:
        score += 30
    if sum((has_latency_metric, has_scale_metric, has_accuracy_metric)) >= 2:
        score += 10
    if 10 <= word_count <= 28:
        score += 15
    elif 6 <= word_count < 10 or 28 < word_count <= 35:
        score += 8

    score = min(100, score)

    # 4. Synthesize XYZ-Formula Rewrite Templates
    detected_tech = sorted(
        {m.group(0) for m in TECH_EXTRACT_RE.finditer(cleaned)},
        key=lambda s: s.lower(),
    )
    tech_phrase = ", ".join(detected_tech[:4]) if detected_tech else "[Primary Tech Stack]"
    core_subject = _extract_core_subject(cleaned, detected_weak_phrase)
    lead_verb = suggested_verbs[0] if suggested_verbs else "Engineered"

    generated_xyz_rewrites: List[Dict[str, str]] = []
    for tpl in xyz_templates:
        rendered_xyz = tpl["pattern"].format(
            verb=lead_verb,
            core_system=core_subject,
            tech_stack=tech_phrase,
        )
        generated_xyz_rewrites.append(
            {
                "id": tpl["id"],
                "focus": tpl["focus"],
                "rewritten_bullet": rendered_xyz,
                "reference_example": tpl["example"],
            }
        )

    diagnostics: List[str] = []
    if detected_weak_phrase:
        diagnostics.append(
            f"Weak opener '{detected_weak_phrase}' detected — replace with a high-ownership verb such as {', '.join(suggested_verbs[:3])}."
        )
    if not any_quantified_metric:
        diagnostics.append(
            "No quantified metric detected — add at least one concrete latency, scale, or accuracy number."
        )
    if word_count < 8:
        diagnostics.append(
            f"Bullet is brief ({word_count} words) — expand with the tech stack used and measurable outcome."
        )
    elif word_count > 30:
        diagnostics.append(
            f"Bullet is lengthy ({word_count} words) — tighten to 14–25 words for fast 6-second recruiter scanning."
        )

    return {
        "original_bullet": cleaned,
        "word_count": word_count,
        "impact_score": score,
        "has_strong_opener": has_strong_opener,
        "detected_weak_phrase": detected_weak_phrase,
        "suggested_verbs": suggested_verbs,
        "metrics_detected": {
            "latency": has_latency_metric,
            "scale": has_scale_metric,
            "accuracy_or_pct": has_accuracy_metric,
            "any": any_quantified_metric,
        },
        "missing_metric_prompts": missing_metric_prompts,
        "diagnostics": diagnostics,
        "detected_technologies": detected_tech,
        "xyz_rewrites": generated_xyz_rewrites,
    }


def analyze_resume_bullets_batch(
    raw_bullets_text: str,
    domain_focus: str = "architecture_systems",
    bank_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Parses one or more resume bullets (newline-separated) and returns per-bullet
    weak-verb diagnostics, missing-metric prompts, XYZ-formula templates, and
    an overall average impact score.
    """
    text = (raw_bullets_text or "").strip()
    if not text:
        raise BulletRewriterError(
            "Please paste at least one resume bullet point to analyze and rewrite."
        )

    lines = [
        ln.strip()
        for ln in text.splitlines()
        if ln.strip() and len(ln.strip().lstrip("-•* ")) >= 3
    ]
    if not lines:
        raise BulletRewriterError("Please enter valid bullet text (at least 3 characters).")
    if len(lines) > 15:
        raise BulletRewriterError("Please analyze up to 15 resume bullets per batch.")

    bank = load_action_verb_bank(bank_path)
    results = [
        analyze_single_resume_bullet(ln, domain_focus=domain_focus, bank=bank)
        for ln in lines
    ]

    avg_score = round(sum(r["impact_score"] for r in results) / len(results), 1)
    weak_verb_count = sum(1 for r in results if not r["has_strong_opener"])
    unquantified_count = sum(1 for r in results if not r["metrics_detected"]["any"])

    return {
        "bullet_count": len(results),
        "average_impact_score": avg_score,
        "weak_verb_count": weak_verb_count,
        "unquantified_count": unquantified_count,
        "domain_focus": domain_focus,
        "verb_categories": bank.get("verb_categories", {}),
        "bullets": results,
    }


def render_rewritten_bullets_markdown(batch_report: Dict[str, Any]) -> str:
    lines: List[str] = [
        "# Polished Resume Bullets (XYZ Impact Formula)",
        "",
        f"- **Bullets Analyzed:** {batch_report['bullet_count']}",
        f"- **Average Impact Score:** {batch_report['average_impact_score']} / 100",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
    ]

    for idx, item in enumerate(batch_report["bullets"], start=1):
        lines.append(f"## Bullet #{idx} (Impact Score: {item['impact_score']}/100)")
        lines.append(f"- **Original:** `{item['original_bullet']}`")
        lines.append(f"- **Recommended Action Verbs:** {', '.join(item['suggested_verbs'])}")
        lines.append("- **XYZ-Formula Rewrite Templates:**")
        for rw in item["xyz_rewrites"]:
            lines.append(f"  - **{rw['focus']}:** {rw['rewritten_bullet']}")
        lines.append("")

    return "\n".join(lines)
