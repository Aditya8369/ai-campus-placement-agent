import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Set, Tuple

STRONG_ACTION_VERBS: Dict[str, Tuple[str, ...]] = {
    "Engineering & Architecture": (
        "architected",
        "built",
        "engineered",
        "designed",
        "developed",
        "implemented",
        "deployed",
        "integrated",
        "migrated",
        "shipped",
        "containerized",
        "instrumented",
    ),
    "Optimization & Reliability": (
        "accelerated",
        "automated",
        "consolidated",
        "cut",
        "decreased",
        "eliminated",
        "hardened",
        "improved",
        "minimized",
        "optimized",
        "reduced",
        "refactored",
        "resolved",
        "scaled",
        "streamlined",
    ),
    "Leadership & Ownership": (
        "championed",
        "coordinated",
        "directed",
        "drove",
        "established",
        "initiated",
        "launched",
        "led",
        "mentored",
        "owned",
        "spearheaded",
        "standardized",
    ),
    "Analytics & Machine Learning": (
        "analyzed",
        "benchmarked",
        "calibrated",
        "classified",
        "evaluated",
        "extracted",
        "forecasted",
        "modeled",
        "parsed",
        "predicted",
        "profiled",
        "trained",
        "validated",
    ),
}

VERB_TO_CATEGORY: Dict[str, str] = {
    verb: category
    for category, verbs in STRONG_ACTION_VERBS.items()
    for verb in verbs
}

WEAK_OPENERS: Tuple[str, ...] = (
    "worked on",
    "helped with",
    "assisted in",
    "responsible for",
    "tasked with",
    "participated in",
    "involved in",
    "did",
    "made",
    "used",
    "learned",
)

# Matches percentages, multipliers, latency units, data sizes, user/request volumes, currency, and counts
METRIC_REGEX = re.compile(
    r"(?:"
    r"\b\d+(?:\.\d+)?\s*%"
    r"|\b\d+(?:\.\d+)?x\b"
    r"|(?:[$₹€£])\s*\d+(?:,\d{3})*(?:\.\d+)?[kKmMbB]?"
    r"|\b\d+(?:,\d{3})*(?:\.\d+)?\+?\s*(?:ms|us|s|sec|seconds|mins|minutes|hours|days|users|students|clients|customers|requests|req/s|rps|qps|queries|rows|records|endpoints|routes|tests|prs|commits|bugs|issues|kb|mb|gb|tb|lpa)\b"
    r"|\bp(?:50|90|95|99)\b"
    r")",
    re.IGNORECASE,
)

# Detects explicit "how / mechanism" connectors characteristic of the 'Z' component in Google's XYZ formula
MECHANISM_CONNECTOR_REGEX = re.compile(
    r"\b(?:by|using|via|through|leveraging|with|backed\s+by|powered\s+by|utilizing)\b",
    re.IGNORECASE,
)

# Detects outcome/impact verbs or result clauses characteristic of the 'X' component
OUTCOME_SIGNAL_REGEX = re.compile(
    r"\b(?:reducing|cutting|improving|increasing|boosting|achieving|saving|preventing|eliminating|lowering|accelerating|scaling|enabling|delivering|resulting\s+in|to\s+achieve|which\s+reduced|which\s+improved)\b",
    re.IGNORECASE,
)


class BulletImpactError(Exception):
    """Raised when resume bullet evaluation inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _extract_clean_bullets(raw_text: Any, max_bullets: int = 30, max_chars: int = 12_000) -> List[str]:
    text = str(raw_text or "").strip()
    if not text:
        raise BulletImpactError("Paste at least one resume bullet point to evaluate.")
    if len(text) > max_chars:
        raise BulletImpactError(f"Input text exceeds {max_chars} characters.")

    bullets: List[str] = []
    for raw_line in text.splitlines():
        cleaned = re.sub(r"^\s*(?:[-*•▪◦]|\d+[.)])\s*", "", raw_line).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        if cleaned:
            bullets.append(cleaned)

    if not bullets:
        raise BulletImpactError("No non-empty resume bullet points were found.")
    if len(bullets) > max_bullets:
        raise BulletImpactError(f"Please evaluate at most {max_bullets} bullet points at once.")
    return bullets


def _build_xyz_rewrite_suggestion(
    bullet: str,
    lead_verb: str,
    has_strong_verb: bool,
    has_metric: bool,
    has_mechanism: bool,
) -> str:
    core_clause = bullet.rstrip(".")
    verb_prefix = lead_verb.capitalize() if has_strong_verb else "Engineered"

    if not has_strong_verb:
        core_clause = re.sub(
            r"^(?:worked\s+on|helped\s+with|assisted\s+in|responsible\s+for|tasked\s+with|participated\s+in|involved\s+in|did|made|used)\s+",
            "",
            core_clause,
            flags=re.IGNORECASE,
        ).strip()

    if not has_metric and not has_mechanism:
        return (
            f"{verb_prefix} {core_clause}, reducing [Y: e.g., API p95 latency by 42% / manual review time by 5 hrs/week] "
            f"by implementing [Z: e.g., indexed SQLite queries and LRU caching]."
        )
    if not has_metric:
        return (
            f"{core_clause}, achieving [Y: e.g., 35% faster throughput / 99.9% uptime across 1,200+ users]."
        )
    if not has_mechanism:
        return (
            f"{core_clause} by leveraging [Z: specific algorithm, data structure, framework, or architectural pattern]."
        )
    return f"{core_clause}."


def evaluate_single_bullet(bullet: str, index: int) -> Dict[str, Any]:
    words = [w for w in bullet.split() if w]
    word_count = len(words)
    first_word_clean = re.sub(r"^[^A-Za-z]+|[^A-Za-z-]+$", "", words[0]).lower() if words else ""
    lower_bullet = bullet.lower()

    matched_weak_opener = next(
        (opener for opener in WEAK_OPENERS if lower_bullet.startswith(opener)),
        None,
    )

    verb_category = VERB_TO_CATEGORY.get(first_word_clean)
    has_strong_verb = verb_category is not None and matched_weak_opener is None

    metric_matches = METRIC_REGEX.findall(bullet)
    unique_metrics: List[str] = []
    seen_m: Set[str] = set()
    for m in metric_matches:
        norm = m.strip()
        if norm.lower() not in seen_m:
            seen_m.add(norm.lower())
            unique_metrics.append(norm)

    has_metric_y = len(unique_metrics) > 0
    has_mechanism_z = bool(MECHANISM_CONNECTOR_REGEX.search(bullet))
    has_outcome_x = has_strong_verb or bool(OUTCOME_SIGNAL_REGEX.search(bullet))

    xyz_components = {
        "X_accomplishment": has_outcome_x,
        "Y_quantified_metric": has_metric_y,
        "Z_technical_mechanism": has_mechanism_z,
    }
    xyz_complete = all(xyz_components.values())

    score = 0
    if has_strong_verb:
        score += 30
    elif matched_weak_opener is None and first_word_clean.endswith("ed"):
        score += 18

    if has_metric_y:
        score += 35 if len(unique_metrics) >= 2 else 28

    if has_mechanism_z:
        score += 25

    if 12 <= word_count <= 32:
        score += 10
    elif 8 <= word_count <= 40:
        score += 5

    score = max(0, min(100, score))

    if score >= 85:
        grade = "Strong XYZ"
    elif score >= 60:
        grade = "Good — Needs Metric/Z"
    else:
        grade = "Weak — Rewrite Recommended"

    diagnostics: List[str] = []
    if matched_weak_opener:
        diagnostics.append(
            f"Opens with passive phrase '{matched_weak_opener}' — lead with a past-tense ownership verb."
        )
    elif not has_strong_verb:
        diagnostics.append(
            f"Lead token '{first_word_clean or 'N/A'}' is not in the high-impact action verb lexicon."
        )
    else:
        diagnostics.append(
            f"Strong lead action verb '{first_word_clean}' ({verb_category})."
        )

    if not has_metric_y:
        diagnostics.append(
            "Missing [Y] quantified metric — add %, latency delta, user scale, or time saved."
        )
    else:
        diagnostics.append(
            f"Quantified [Y] signals detected: {', '.join(unique_metrics)}."
        )

    if not has_mechanism_z:
        diagnostics.append(
            "Missing [Z] implementation mechanism — specify 'by using / via <tech, pattern, or optimization>'."
        )

    if word_count > 35:
        diagnostics.append(
            f"Bullet is {word_count} words long — tighten to 15–28 words for 1–2 line resume scannability."
        )

    rewrite_suggestion = _build_xyz_rewrite_suggestion(
        bullet=bullet,
        lead_verb=first_word_clean,
        has_strong_verb=has_strong_verb,
        has_metric=has_metric_y,
        has_mechanism=has_mechanism_z,
    )

    return {
        "index": index,
        "original": bullet,
        "word_count": word_count,
        "lead_verb": first_word_clean,
        "verb_category": verb_category or "Unclassified",
        "has_strong_verb": has_strong_verb,
        "metrics_found": unique_metrics,
        "xyz_components": xyz_components,
        "xyz_complete": xyz_complete,
        "score": score,
        "grade": grade,
        "diagnostics": diagnostics,
        "rewrite_suggestion": rewrite_suggestion,
    }


def evaluate_resume_bullets(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Evaluates a multi-line block of resume bullets for strong action verbs,
    quantified metrics, and Google's XYZ impact structure.
    """
    if not isinstance(payload, dict):
        raise BulletImpactError("Invalid request payload.")

    target_role = re.sub(r"\s+", " ", str(payload.get("target_role") or "Software Engineering (SDE-1)")).strip()
    bullets = _extract_clean_bullets(payload.get("bullets_text"))

    results = [evaluate_single_bullet(b, idx + 1) for idx, b in enumerate(bullets)]
    total = len(results)
    avg_score = round(sum(r["score"] for r in results) / total, 1)
    strong_verb_count = sum(1 for r in results if r["has_strong_verb"])
    quantified_count = sum(1 for r in results if r["xyz_components"]["Y_quantified_metric"])
    xyz_complete_count = sum(1 for r in results if r["xyz_complete"])

    md_lines = [
        f"# Resume Bullet XYZ Impact Audit ({target_role})",
        "",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Bullets Evaluated:** {total}",
        f"- **Average XYZ Impact Score:** {avg_score}/100",
        f"- **Strong Action Verbs:** {strong_verb_count}/{total}",
        f"- **Quantified Metrics ([Y]):** {quantified_count}/{total}",
        f"- **Complete XYZ Structure:** {xyz_complete_count}/{total}",
        "",
        "## Per-Bullet Audit & XYZ Rewrites",
        "",
    ]

    for r in results:
        md_lines.extend(
            [
                f"### Bullet #{r['index']} — {r['score']}/100 ({r['grade']})",
                f"- **Original:** {r['original']}",
                f"- **XYZ Checklist:** X (Accomplishment)={'Yes' if r['xyz_components']['X_accomplishment'] else 'No'} | "
                f"Y (Metric)={'Yes' if r['xyz_components']['Y_quantified_metric'] else 'No'} | "
                f"Z (Mechanism)={'Yes' if r['xyz_components']['Z_technical_mechanism'] else 'No'}",
                f"- **Suggested XYZ Rewrite:** {r['rewrite_suggestion']}",
                "",
            ]
        )

    return {
        "target_role": target_role,
        "summary": {
            "total_bullets": total,
            "average_score": avg_score,
            "strong_verb_count": strong_verb_count,
            "quantified_count": quantified_count,
            "xyz_complete_count": xyz_complete_count,
        },
        "verb_lexicon_preview": STRONG_ACTION_VERBS,
        "bullets": results,
        "markdown_export": "\n".join(md_lines),
    }