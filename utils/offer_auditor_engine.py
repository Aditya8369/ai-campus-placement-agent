import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

NON_LEGAL_EDUCATIONAL_DISCLAIMER = (
    "Educational Information Only — Not Legal Advice: This clause scanner highlights common "
    "Indian campus and startup offer-letter patterns (service bonds, notice periods, variable-pay "
    "conditions, IP assignment, and restrictive covenants) solely for educational preparation "
    "and HR clarification. It does not constitute formal legal counsel; consult a qualified "
    "advocate or your university Training & Placement Office before executing binding agreements."
)


class OfferAuditorError(Exception):
    """Raised when offer-letter text input fails validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_offer_clause_rules(rules_path: Optional[str] = None) -> List[Dict[str, Any]]:
    path = rules_path or os.path.join("data", "offer_clause_rules.json")
    if not os.path.exists(path):
        raise OfferAuditorError(
            f"Offer clause rulebook not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data.get("rules", [])


def _extract_snippet_around_span(text: str, start: int, end: int, window: int = 110) -> str:
    left = max(0, start - window)
    right = min(len(text), end + window)
    snippet = " ".join(text[left:right].split())
    prefix = "..." if left > 0 else ""
    suffix = "..." if right < len(text) else ""
    return f"{prefix}{snippet}{suffix}"


def _extract_numeric_offer_terms(text: str) -> Dict[str, Any]:
    # Extract bond amounts (e.g., Rs. 1,50,000 / INR 2,00,000 / ₹1.5 Lakhs)
    bond_amount_match = re.search(
        r"(?:bond|damages|penalty|sum\s+of|pay)[^.\n]{0,60}?"
        r"((?:₹|Rs\.?|INR)\s*[0-9,]+(?:\.[0-9]+)?(?:\s*(?:lakhs?|lacs?|lpa))?)",
        text,
        flags=re.IGNORECASE,
    )
    bond_duration_match = re.search(
        r"(?:bond|service\s+agreement|minimum\s+service|lock[-\s]?in)[^.\n]{0,60}?"
        r"\b(\d{1,2}\s*(?:months?|years?))\b",
        text,
        flags=re.IGNORECASE,
    )
    notice_match = re.search(
        r"(?:notice\s+period|prior\s+written\s+notice|notice\s+of)[^.\n]{0,45}?"
        r"\b(\d{1,3}\s*days|\d{1,2}\s*months?|two\s+months|three\s+months)\b",
        text,
        flags=re.IGNORECASE,
    )
    variable_pct_match = re.search(
        r"(?:variable\s+pay|performance\s+bonus)[^.\n]{0,45}?\b(\d{1,2}(?:\.\d+)?\s*%)\b",
        text,
        flags=re.IGNORECASE,
    )

    return {
        "detected_bond_amount": bond_amount_match.group(1).strip() if bond_amount_match else "None detected",
        "detected_bond_duration": bond_duration_match.group(1).strip() if bond_duration_match else "None detected",
        "detected_notice_period": notice_match.group(1).strip() if notice_match else "Not explicitly specified",
        "detected_variable_share": variable_pct_match.group(1).strip() if variable_pct_match else "Conditional / Unspecified",
    }


def audit_offer_letter_clauses(
    offer_text: str,
    rules_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Deterministically scans pasted offer-letter or appointment-letter text for
    Indian campus & startup contract red flags (service bonds, notice periods,
    variable-pay conditions, blanket IP assignment, non-compete clauses) and
    outputs prioritized HR clarification questions plus a non-legal disclaimer.
    """
    raw = (offer_text or "").strip()
    if len(raw) < 40:
        raise OfferAuditorError(
            "Please paste at least 40 characters of offer-letter clause text to run an audit."
        )
    if len(raw) > 35000:
        raise OfferAuditorError("Offer letter text exceeds maximum allowed length of 35,000 characters.")

    rules = load_offer_clause_rules(rules_path)
    extracted_terms = _extract_numeric_offer_terms(raw)

    flagged_clauses: List[Dict[str, Any]] = []
    prioritized_hr_questions: List[Dict[str, str]] = []
    seen_questions: set[str] = set()
    total_penalty = 0

    for rule in rules:
        matched_spans: List[str] = []
        for pat in rule.get("patterns", []):
            for m in re.finditer(pat, raw, flags=re.IGNORECASE):
                snip = _extract_snippet_around_span(raw, m.start(), m.end())
                if snip not in matched_spans:
                    matched_spans.append(snip)
                if len(matched_spans) >= 2:
                    break
            if len(matched_spans) >= 2:
                break

        if matched_spans:
            total_penalty += int(rule.get("penalty_points", 10))
            flagged_clauses.append(
                {
                    "id": rule["id"],
                    "category": rule["category"],
                    "title": rule["title"],
                    "severity": rule["severity"],
                    "why_it_matters": rule["why_it_matters"],
                    "matched_excerpts": matched_spans,
                    "hr_questions": rule.get("hr_questions", []),
                }
            )
            for q in rule.get("hr_questions", []):
                if q not in seen_questions:
                    seen_questions.add(q)
                    prioritized_hr_questions.append(
                        {
                            "category": rule["category"],
                            "severity": rule["severity"],
                            "question": q,
                        }
                    )

    caution_score = min(100, total_penalty)
    if caution_score >= 45:
        overall_tier = "High Clause Density — Review Bonds, Notice & IP Clauses with HR Before Signing"
    elif caution_score >= 20:
        overall_tier = "Moderate Standard Clauses — Clarify Variable Pay & Notice Buyout Terms"
    else:
        overall_tier = "Low Restrictive Clause Density — Standard Terms Detected"

    word_count = len([w for w in raw.split() if w])

    audit_result = {
        "disclaimer": NON_LEGAL_EDUCATIONAL_DISCLAIMER,
        "is_educational_only": True,
        "summary": {
            "caution_score": caution_score,
            "overall_tier": overall_tier,
            "flagged_clauses_count": len(flagged_clauses),
            "hr_questions_count": len(prioritized_hr_questions),
            "word_count": word_count,
            **extracted_terms,
        },
        "flagged_clauses": flagged_clauses,
        "hr_questions": prioritized_hr_questions,
    }
    audit_result["markdown_report"] = render_offer_audit_markdown(audit_result)
    return audit_result


def render_offer_audit_markdown(audit: Dict[str, Any]) -> str:
    s = audit["summary"]
    lines: List[str] = [
        "# Offer Letter Clause & HR Clarification Checklist",
        "",
        f"> **{audit['disclaimer']}**",
        "",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Clause Caution Index:** **{s['caution_score']} / 100** ({s['overall_tier']})",
        f"- **Detected Bond Amount / Duration:** `{s['detected_bond_amount']}` / `{s['detected_bond_duration']}`",
        f"- **Detected Notice Period:** `{s['detected_notice_period']}`",
        f"- **Detected Variable Pay Share:** `{s['detected_variable_share']}`",
        "",
        "## 1. Flagged Contract Clauses",
        "",
    ]

    if audit["flagged_clauses"]:
        for cl in audit["flagged_clauses"]:
            lines.extend(
                [
                    f"### [{cl['severity']}] {cl['title']} ({cl['category']})",
                    f"- **Why It Matters:** {cl['why_it_matters']}",
                ]
            )
            for ex in cl["matched_excerpts"]:
                lines.append(f"- **Matched Excerpt:** *\"{ex}\"*")
            lines.append("")
    else:
        lines.append("_No high-caution bond, extended notice, or restrictive IP clauses matched._")
        lines.append("")

    lines.extend(["## 2. Prioritized Questions to Ask HR Before Signing", ""])
    if audit["hr_questions"]:
        for idx, item in enumerate(audit["hr_questions"], start=1):
            lines.append(f"{idx}. **[{item['category']}]** {item['question']}")
    else:
        lines.append("1. Confirm joining date, onboarding location, and monthly CTC break-up annexure.")

    lines.append("")
    return "\n".join(lines)
