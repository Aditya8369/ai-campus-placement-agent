import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

DEFAULT_CRITERIA: List[Dict[str, Any]] = [
    {
        "id": "role_alignment",
        "label": "Role & Engineering Alignment",
        "description": "Quality of core engineering work, ownership, and product impact.",
        "default_weight": 5,
    },
    {
        "id": "tech_stack_growth",
        "label": "Tech Stack & Learning Curve",
        "description": "Modern tooling, code review culture, and long-term skill compounding.",
        "default_weight": 4,
    },
    {
        "id": "compensation_stability",
        "label": "Guaranteed In-Hand & Benefits",
        "description": "Fixed base pay, realistic variable component, and relocation/health perks.",
        "default_weight": 4,
    },
    {
        "id": "location_cost",
        "label": "Location & Cost of Living",
        "description": "Commute convenience, city living expenses, and proximity to support network.",
        "default_weight": 3,
    },
    {
        "id": "mentorship_culture",
        "label": "Mentorship & Team Culture",
        "description": "Onboarding structure, manager support, and sustainable work-life balance.",
        "default_weight": 4,
    },
    {
        "id": "ppo_brand_value",
        "label": "PPO Conversion & Brand Signal",
        "description": "Return-offer track record (for internships) and resume recognition.",
        "default_weight": 3,
    },
]

MAX_OFFERS_ALLOWED = 4
MIN_WEIGHT = 1
MAX_WEIGHT = 5
MIN_SCORE = 1.0
MAX_SCORE = 10.0


class OfferDecisionError(Exception):
    """Raised when offer matrix inputs or export options fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _normalize_weights(raw_weights: Any) -> List[Dict[str, Any]]:
    weights_input: Dict[str, Any] = raw_weights if isinstance(raw_weights, dict) else {}
    normalized: List[Dict[str, Any]] = []

    for crit in DEFAULT_CRITERIA:
        cid = crit["id"]
        raw_val = weights_input.get(cid, crit["default_weight"])
        try:
            weight_int = int(raw_val)
        except (TypeError, ValueError) as exc:
            raise OfferDecisionError(
                f"Weight for '{crit['label']}' must be an integer between {MIN_WEIGHT} and {MAX_WEIGHT}."
            ) from exc

        if not (MIN_WEIGHT <= weight_int <= MAX_WEIGHT):
            raise OfferDecisionError(
                f"Weight for '{crit['label']}' must be between {MIN_WEIGHT} and {MAX_WEIGHT} (got {weight_int})."
            )

        normalized.append(
            {
                "id": cid,
                "label": crit["label"],
                "description": crit["description"],
                "weight": weight_int,
            }
        )

    total_raw_weight = sum(item["weight"] for item in normalized)
    for item in normalized:
        item["normalized_weight_pct"] = round((item["weight"] / total_raw_weight) * 100.0, 2)

    return normalized


def _normalize_offers(
    raw_offers: Any,
    criteria_list: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    if not isinstance(raw_offers, list) or len(raw_offers) == 0:
        raise OfferDecisionError("Please provide at least 1 offer to evaluate.")

    if len(raw_offers) > MAX_OFFERS_ALLOWED:
        raise OfferDecisionError(
            f"You can compare at most {MAX_OFFERS_ALLOWED} offers side-by-side (received {len(raw_offers)})."
        )

    normalized_offers: List[Dict[str, Any]] = []
    for idx, entry in enumerate(raw_offers, start=1):
        if not isinstance(entry, dict):
            raise OfferDecisionError(f"Offer #{idx} must be a valid object.")

        company = str(entry.get("company") or "").strip()
        role = str(entry.get("role") or "").strip()
        if not company:
            raise OfferDecisionError(f"Offer #{idx} is missing a company name.")

        raw_scores = entry.get("scores") if isinstance(entry.get("scores"), dict) else {}
        clean_scores: Dict[str, float] = {}

        for crit in criteria_list:
            cid = crit["id"]
            raw_s = raw_scores.get(cid, 5.0)
            try:
                score_val = float(raw_s)
            except (TypeError, ValueError) as exc:
                raise OfferDecisionError(
                    f"Score for '{crit['label']}' on {company} must be a number between {MIN_SCORE:g} and {MAX_SCORE:g}."
                ) from exc

            if not (MIN_SCORE <= score_val <= MAX_SCORE):
                raise OfferDecisionError(
                    f"Score for '{crit['label']}' on {company} must be between {MIN_SCORE:g} and {MAX_SCORE:g}."
                )
            clean_scores[cid] = round(score_val, 2)

        normalized_offers.append(
            {
                "offer_id": str(entry.get("offer_id") or f"offer-{idx}"),
                "company": company[:120],
                "role": (role or "Software Engineer")[:120],
                "location": str(entry.get("location") or "").strip()[:120],
                "notes": str(entry.get("notes") or "").strip()[:500],
                "scores": clean_scores,
            }
        )

    return normalized_offers


def evaluate_offer_matrix(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Computes normalized weighted totals (0–100 scale) across up to 4 placement/internship
    offers using user-customized criterion weights (1–5) and criterion scores (1–10).

    Formula:
      normalized_total_100 = sum((score_i / 10.0) * weight_i) / sum(weight_i) * 100
    """
    if not isinstance(payload, dict):
        raise OfferDecisionError("Invalid offer matrix payload.")

    criteria = _normalize_weights(payload.get("weights"))
    offers = _normalize_offers(payload.get("offers"), criteria)

    total_weight = sum(c["weight"] for c in criteria)
    evaluated_offers: List[Dict[str, Any]] = []

    for offer in offers:
        breakdown: List[Dict[str, Any]] = []
        raw_weighted_sum = 0.0

        for crit in criteria:
            cid = crit["id"]
            score_10 = offer["scores"][cid]
            weight = crit["weight"]
            weighted_points = score_10 * weight
            raw_weighted_sum += weighted_points

            normalized_contribution = round(
                ((score_10 / MAX_SCORE) * (weight / total_weight)) * 100.0, 2
            )
            breakdown.append(
                {
                    "criterion_id": cid,
                    "label": crit["label"],
                    "weight": weight,
                    "normalized_weight_pct": crit["normalized_weight_pct"],
                    "raw_score": score_10,
                    "weighted_points": round(weighted_points, 2),
                    "normalized_contribution_pct": normalized_contribution,
                }
            )

        max_possible_weighted = total_weight * MAX_SCORE
        normalized_total = round((raw_weighted_sum / max_possible_weighted) * 100.0, 2)

        evaluated_offers.append(
            {
                **offer,
                "raw_weighted_sum": round(raw_weighted_sum, 2),
                "max_possible_weighted": round(max_possible_weighted, 2),
                "normalized_total": normalized_total,
                "breakdown": breakdown,
            }
        )

    ranked = sorted(
        evaluated_offers,
        key=lambda o: (-o["normalized_total"], o["company"].lower()),
    )

    top_score = ranked[0]["normalized_total"]
    winners = [o for o in ranked if o["normalized_total"] == top_score]
    for rank_idx, item in enumerate(ranked, start=1):
        item["rank"] = 1 if item["normalized_total"] == top_score else rank_idx
        item["is_winner"] = item["normalized_total"] == top_score

    return {
        "criteria": criteria,
        "total_weight_units": total_weight,
        "offer_count": len(evaluated_offers),
        "offers": evaluated_offers,
        "ranked_offers": ranked,
        "top_score": top_score,
        "winner_companies": [w["company"] for w in winners],
        "is_tie": len(winners) > 1,
    }


def export_offer_matrix(
    evaluation: Dict[str, Any],
    export_format: str = "markdown",
) -> tuple[str, str, str]:
    """
    Serializes the evaluated offer decision matrix into either:
      - GitHub Flavored Markdown (`.md`)
      - Structured JSON (`.json`, schema `campus-offer-decision-matrix-v1`)
    """
    clean_fmt = (export_format or "markdown").strip().lower()
    if clean_fmt in ("md", "markdown"):
        offers = evaluation["offers"]
        criteria = evaluation["criteria"]
        winners = ", ".join(evaluation["winner_companies"])
        header_cols = ["Criterion", "Weight (1–5)", "Norm. Weight"] + [
            f"{o['company']} ({o['role']})" for o in offers
        ]
        sep_cols = [":---", ":---:", ":---:"] + [":---:" for _ in offers]

        lines: List[str] = [
            "# Multi-Offer Decision Matrix & Weighted Trade-Off Comparison",
            "",
            f"- **Top Ranked Offer:** {winners} (**{evaluation['top_score']:.2f} / 100**)",
            f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            "",
            "| " + " | ".join(header_cols) + " |",
            "| " + " | ".join(sep_cols) + " |",
        ]

        for crit in criteria:
            cid = crit["id"]
            row_cells = [
                crit["label"],
                str(crit["weight"]),
                f"{crit['normalized_weight_pct']:.1f}%",
            ]
            for offer in offers:
                sc = offer["scores"][cid]
                row_cells.append(f"{sc:g} / 10")
            lines.append("| " + " | ".join(row_cells) + " |")

        total_row = ["**Normalized Weighted Total**", f"**{evaluation['total_weight_units']}**", "**100.0%**"] + [
            f"**{o['normalized_total']:.2f} / 100**" for o in offers
        ]
        lines.append("| " + " | ".join(total_row) + " |")
        lines.append("")

        return (
            "\n".join(lines),
            "text/markdown; charset=utf-8",
            "offer_decision_matrix.md",
        )

    if clean_fmt == "json":
        payload = {
            "schema": "campus-offer-decision-matrix-v1",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            **evaluation,
        }
        return (
            json.dumps(payload, indent=2, ensure_ascii=False),
            "application/json; charset=utf-8",
            "offer_decision_matrix.json",
        )

    raise OfferDecisionError("Export format must be either 'markdown' or 'json'.")
