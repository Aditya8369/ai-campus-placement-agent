import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Sequence, Tuple

DEFAULT_WEIGHTS: Dict[str, float] = {
    "base_compensation": 30.0,
    "growth": 25.0,
    "tech_stack": 20.0,
    "location": 15.0,
    "bond_terms": 10.0,
}

CRITERION_LABELS: Dict[str, str] = {
    "base_compensation": "Base Compensation",
    "growth": "Career & Learning Growth",
    "tech_stack": "Tech Stack & Role Fit",
    "location": "Location & Work Mode",
    "bond_terms": "Bond & Notice Flexibility",
}

WORK_MODES: Tuple[str, ...] = ("Hybrid", "Remote", "On-Site")


class OfferMatrixError(Exception):
    """Raised when multi-offer decision matrix inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _clean_text(raw: Any, fallback: str, max_len: int = 120) -> str:
    cleaned = re.sub(r"\s+", " ", str(raw or "")).strip()
    if not cleaned:
        return fallback
    return cleaned[:max_len]


def _escape_md(val: Any) -> str:
    return str(val or "").replace("|", "\\|").replace("\n", " ").strip()


def _parse_bounded_float(
    raw: Any,
    field_label: str,
    low: float,
    high: float,
    default: Optional[float] = None,
) -> float:
    if raw is None or str(raw).strip() == "":
        if default is not None:
            return float(default)
        raise OfferMatrixError(f"'{field_label}' is required.")
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise OfferMatrixError(f"'{field_label}' must be a valid number.") from exc
    if not (low <= val <= high):
        raise OfferMatrixError(f"'{field_label}' must be between {low} and {high}.")
    return val


def _normalize_weights(raw_weights: Any) -> Dict[str, float]:
    if not isinstance(raw_weights, dict):
        return dict(DEFAULT_WEIGHTS)

    parsed: Dict[str, float] = {}
    for key, default_val in DEFAULT_WEIGHTS.items():
        parsed[key] = _parse_bounded_float(
            raw_weights.get(key, default_val),
            f"weight.{key}",
            0.0,
            100.0,
            default=default_val,
        )

    total = sum(parsed.values())
    if total <= 0.0:
        raise OfferMatrixError("At least one criterion weight must be greater than 0.")

    return {k: round((v / total) * 100.0, 2) for k, v in parsed.items()}


def _score_bond_and_notice(bond_months: int, bond_penalty_lpa: float, notice_days: int) -> float:
    score = 100.0
    if bond_months > 0:
        score -= min(55.0, bond_months * 2.2)
    if bond_penalty_lpa > 0.0:
        score -= min(25.0, bond_penalty_lpa * 6.0)
    if notice_days > 30:
        score -= min(20.0, (notice_days - 30) * 0.3)
    return round(max(0.0, min(100.0, score)), 1)


def _validate_offers(raw_offers: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw_offers, list):
        raise OfferMatrixError("'offers' must be a list of 2 to 4 offer objects.")
    if len(raw_offers) < 2:
        raise OfferMatrixError("Provide at least 2 competing offers to compare.")
    if len(raw_offers) > 4:
        raise OfferMatrixError("A maximum of 4 competing offers can be compared at once.")

    validated: List[Dict[str, Any]] = []
    for idx, entry in enumerate(raw_offers, start=1):
        if not isinstance(entry, dict):
            raise OfferMatrixError(f"Offer #{idx} must be a JSON object.")

        company = _clean_text(entry.get("company_name"), f"Offer {idx}", max_len=80)
        role = _clean_text(entry.get("role_title"), "Software Engineer", max_len=80)
        location_city = _clean_text(entry.get("location_city"), "Bengaluru", max_len=60)
        work_mode = _clean_text(entry.get("work_mode"), "Hybrid", max_len=20)
        if work_mode not in WORK_MODES:
            work_mode = "Hybrid"

        base_lpa = _parse_bounded_float(
            entry.get("base_lpa"),
            f"{company} base_lpa",
            0.5,
            250.0,
        )
        total_ctc_lpa = _parse_bounded_float(
            entry.get("total_ctc_lpa", base_lpa),
            f"{company} total_ctc_lpa",
            base_lpa,
            350.0,
            default=base_lpa,
        )
        growth_rating = _parse_bounded_float(
            entry.get("growth_rating", 7.5),
            f"{company} growth_rating",
            1.0,
            10.0,
            default=7.5,
        )
        tech_rating = _parse_bounded_float(
            entry.get("tech_stack_rating", 7.5),
            f"{company} tech_stack_rating",
            1.0,
            10.0,
            default=7.5,
        )
        location_rating = _parse_bounded_float(
            entry.get("location_rating", 7.5),
            f"{company} location_rating",
            1.0,
            10.0,
            default=7.5,
        )
        bond_months = int(
            round(
                _parse_bounded_float(
                    entry.get("bond_months", 0),
                    f"{company} bond_months",
                    0.0,
                    60.0,
                    default=0.0,
                )
            )
        )
        bond_penalty_lpa = _parse_bounded_float(
            entry.get("bond_penalty_lpa", 0.0),
            f"{company} bond_penalty_lpa",
            0.0,
            50.0,
            default=0.0,
        )
        notice_days = int(
            round(
                _parse_bounded_float(
                    entry.get("notice_days", 30),
                    f"{company} notice_days",
                    0.0,
                    180.0,
                    default=30.0,
                )
            )
        )
        tech_summary = _clean_text(
            entry.get("tech_stack_summary"),
            "Backend / Full-Stack",
            max_len=100,
        )

        validated.append(
            {
                "slot": idx,
                "company_name": company,
                "role_title": role,
                "base_lpa": round(base_lpa, 2),
                "total_ctc_lpa": round(total_ctc_lpa, 2),
                "growth_rating": round(growth_rating, 1),
                "tech_stack_rating": round(tech_rating, 1),
                "tech_stack_summary": tech_summary,
                "location_city": location_city,
                "work_mode": work_mode,
                "location_rating": round(location_rating, 1),
                "bond_months": bond_months,
                "bond_penalty_lpa": round(bond_penalty_lpa, 2),
                "notice_days": notice_days,
            }
        )

    return validated


def compare_job_offers(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Scores and ranks 2 to 4 competing job offers across Base Compensation,
    Career Growth, Tech Stack, Location, and Bond/Notice Terms, emitting
    structured comparison rows and a GitHub Flavored Markdown export.
    """
    if not isinstance(payload, dict):
        raise OfferMatrixError("Invalid request payload.")

    offers = _validate_offers(payload.get("offers"))
    weights = _normalize_weights(payload.get("weights"))

    max_base_lpa = max(o["base_lpa"] for o in offers)
    evaluated: List[Dict[str, Any]] = []

    for offer in offers:
        base_score = round((offer["base_lpa"] / max_base_lpa) * 100.0, 1)
        growth_score = round(offer["growth_rating"] * 10.0, 1)
        tech_score = round(offer["tech_stack_rating"] * 10.0, 1)
        location_score = round(offer["location_rating"] * 10.0, 1)
        bond_score = _score_bond_and_notice(
            bond_months=offer["bond_months"],
            bond_penalty_lpa=offer["bond_penalty_lpa"],
            notice_days=offer["notice_days"],
        )

        criterion_scores = {
            "base_compensation": base_score,
            "growth": growth_score,
            "tech_stack": tech_score,
            "location": location_score,
            "bond_terms": bond_score,
        }

        weighted_total = round(
            sum((criterion_scores[k] * weights[k]) / 100.0 for k in DEFAULT_WEIGHTS),
            2,
        )

        bond_label = (
            f"{offer['bond_months']} mo"
            + (f" (₹{offer['bond_penalty_lpa']}L)" if offer["bond_penalty_lpa"] > 0 else "")
            if offer["bond_months"] > 0
            else "No Bond"
        )

        evaluated.append(
            {
                **offer,
                "bond_label": bond_label,
                "criterion_scores": criterion_scores,
                "weighted_score": weighted_total,
            }
        )

    ranked = sorted(
        evaluated,
        key=lambda o: (o["weighted_score"], o["base_lpa"], -o["bond_months"]),
        reverse=True,
    )
    for rank_idx, item in enumerate(ranked, start=1):
        item["rank"] = rank_idx

    winner = ranked[0]
    runner_up = ranked[1]
    margin = round(winner["weighted_score"] - runner_up["weighted_score"], 2)

    highest_base_offer = max(evaluated, key=lambda o: o["base_lpa"])
    best_growth_offer = max(evaluated, key=lambda o: o["growth_rating"])

    from utils.formatters import format_package

    md_lines: List[str] = [
        "# Multi-Offer Weighted Decision Matrix Comparison",
        "",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Top Ranked Offer:** **{winner['company_name']} — {winner['role_title']}** (`{winner['weighted_score']}/100`, +{margin} pts over {runner_up['company_name']})",
        f"- **Highest Fixed Base:** {highest_base_offer['company_name']} (`{format_package(highest_base_offer['base_lpa'], assume_lpa=True)}`)",
        f"- **Highest Growth Score:** {best_growth_offer['company_name']} (`{best_growth_offer['growth_rating']}/10`)",
        f"- **Normalized Weights:** Base `{weights['base_compensation']}%` | Growth `{weights['growth']}%` | Tech Stack `{weights['tech_stack']}%` | Location `{weights['location']}%` | Bond Terms `{weights['bond_terms']}%`",
        "",
        "## Side-by-Side Offer Comparison",
        "",
    ]

    header_cols = ["Criterion"] + [
        f"#{o['rank']} {_escape_md(o['company_name'])}" for o in ranked
    ]
    md_lines.append("| " + " | ".join(header_cols) + " |")
    md_lines.append("| " + " | ".join(["---"] * len(header_cols)) + " |")

    comparison_rows: List[Tuple[str, List[str]]] = [
        ("Role Title", [_escape_md(o["role_title"]) for o in ranked]),
        (
            f"Fixed Base ({weights['base_compensation']}%)",
            [f"**{format_package(o['base_lpa'], assume_lpa=True)}** (Score: {o['criterion_scores']['base_compensation']})" for o in ranked],
        ),
        ("Total CTC", [f"{format_package(o['total_ctc_lpa'], assume_lpa=True)}" for o in ranked]),
        (
            f"Growth ({weights['growth']}%)",
            [f"{o['growth_rating']}/10 (Score: {o['criterion_scores']['growth']})" for o in ranked],
        ),
        (
            f"Tech Stack ({weights['tech_stack']}%)",
            [f"{_escape_md(o['tech_stack_summary'])} ({o['tech_stack_rating']}/10)" for o in ranked],
        ),
        (
            f"Location ({weights['location']}%)",
            [f"{_escape_md(o['location_city'])} · {o['work_mode']} ({o['location_rating']}/10)" for o in ranked],
        ),
        (
            f"Bond & Notice ({weights['bond_terms']}%)",
            [f"{o['bond_label']} · {o['notice_days']}d notice (Score: {o['criterion_scores']['bond_terms']})" for o in ranked],
        ),
        (
            "**Weighted Total Score**",
            [f"**{o['weighted_score']} / 100**" for o in ranked],
        ),
    ]

    for row_label, row_vals in comparison_rows:
        md_lines.append("| " + " | ".join([row_label, *row_vals]) + " |")
    md_lines.append("")

    return {
        "weights_normalized": weights,
        "criterion_labels": CRITERION_LABELS,
        "winner": {
            "company_name": winner["company_name"],
            "role_title": winner["role_title"],
            "weighted_score": winner["weighted_score"],
            "margin_over_second": margin,
        },
        "offers_ranked": ranked,
        "markdown_export": "\n".join(md_lines),
    }