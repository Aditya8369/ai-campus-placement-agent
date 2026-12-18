import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

EDUCATIONAL_DISCLAIMER = (
    "Educational Guidance Only — Not Legal Advice: This checklist is provided solely for "
    "educational awareness to help graduating students understand common campus offer-letter "
    "terms in India. It is NOT legal, tax, or financial advice. Always consult a qualified "
    "advocate or legal advisor before signing binding employment contracts."
)


class OfferChecklistError(Exception):
    """Raised when offer-letter checklist inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_offer_clause_guide(guide_path: Optional[str] = None) -> Dict[str, Any]:
    path = guide_path or os.path.join("data", "offer_clause_guide.json")
    if not os.path.exists(path):
        raise OfferChecklistError(
            f"Offer clause reference guide not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not data.get("disclaimer"):
        data["disclaimer"] = EDUCATIONAL_DISCLAIMER
    return data


def audit_offer_letter_clauses(
    offer_text: str = "",
    checked_clause_ids: Optional[List[str]] = None,
    company_name: str = "",
    guide_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Audits pasted offer-letter text and/or student-verified clause checkboxes against
    curated India campus employment norms:
      - Highlights potential red-flag clauses with matched excerpts and severity.
      - Compiles polite, non-confrontational clarifying questions to ask HR.
      - Always attaches an explicit educational-guidance (non-legal-advice) disclaimer.
    """
    guide = load_offer_clause_guide(guide_path)
    clauses: List[Dict[str, Any]] = guide.get("clauses") or []
    clean_text = (offer_text or "").strip()
    clean_company = (company_name or "Target Employer").strip()[:120]
    verified_set = {str(cid).strip() for cid in (checked_clause_ids or []) if str(cid).strip()}

    if not clean_text and not verified_set:
        raise OfferChecklistError(
            "Please paste offer-letter text to scan or check at least one clause item to generate your checklist."
        )

    audited_items: List[Dict[str, Any]] = []
    red_flag_count = 0
    verified_count = 0
    hr_questions: List[Dict[str, str]] = []

    for clause in clauses:
        cid = clause["id"]
        matched_snippets: List[str] = []

        if clean_text:
            for pattern_str in clause.get("red_flag_patterns", []):
                try:
                    regex = re.compile(pattern_str, re.IGNORECASE)
                except re.error:
                    continue
                for match in regex.finditer(clean_text):
                    start = max(0, match.start() - 35)
                    end = min(len(clean_text), match.end() + 45)
                    snippet = " ".join(clean_text[start:end].split())
                    if snippet not in matched_snippets:
                        matched_snippets.append(snippet)

        has_red_flag = len(matched_snippets) > 0
        is_verified = cid in verified_set

        if has_red_flag:
            red_flag_count += 1
            status = "red_flag"
            status_label = "Red Flag Detected — Clarify With HR"
        elif is_verified:
            verified_count += 1
            status = "verified"
            status_label = "Reviewed & Verified"
        else:
            status = "needs_review"
            status_label = "Pending Verification in Offer Annexure"

        audited_items.append(
            {
                "id": cid,
                "title": clause["title"],
                "category": clause["category"],
                "severity": clause.get("severity_if_flagged", "medium"),
                "status": status,
                "status_label": status_label,
                "has_red_flag": has_red_flag,
                "is_verified": is_verified,
                "matched_snippets": matched_snippets[:3],
                "what_to_check": clause["what_to_check"],
                "green_flag_benchmark": clause["green_flag_benchmark"],
                "polite_hr_question": clause["polite_hr_question"],
            }
        )

        # Include polite HR questions for flagged clauses and unverified items
        if has_red_flag or not is_verified:
            hr_questions.append(
                {
                    "clause_id": cid,
                    "clause_title": clause["title"],
                    "priority": "High Priority (Red Flag)" if has_red_flag else "Standard Verification",
                    "question": clause["polite_hr_question"],
                }
            )

    total_clauses = len(audited_items)
    clarity_score = max(
        0,
        round(((total_clauses - red_flag_count) / max(1, total_clauses)) * 100.0, 1),
    )

    return {
        "disclaimer": guide.get("disclaimer", EDUCATIONAL_DISCLAIMER),
        "is_legal_advice": False,
        "company_name": clean_company,
        "summary": {
            "total_clauses": total_clauses,
            "red_flags_detected": red_flag_count,
            "verified_clauses": verified_count,
            "pending_clauses": total_clauses - red_flag_count - verified_count,
            "clarity_score_pct": clarity_score,
        },
        "clauses": audited_items,
        "hr_clarifying_questions": hr_questions,
    }


def export_offer_checklist(
    audit_result: Dict[str, Any],
    export_format: str = "markdown",
) -> tuple[str, str, str]:
    """
    Exports the offer-letter clause checklist and polite HR questions as
    GitHub Flavored Markdown (`.md`) or structured JSON (`.json`).
    """
    clean_fmt = (export_format or "markdown").strip().lower()
    disclaimer = audit_result.get("disclaimer", EDUCATIONAL_DISCLAIMER)
    company = audit_result.get("company_name") or "Target Employer"

    if clean_fmt in ("md", "markdown"):
        summary = audit_result["summary"]
        lines: List[str] = [
            f"# Offer-Letter Clause Review Checklist — {company}",
            "",
            f"> **{disclaimer}**",
            "",
            f"- **Clauses Audited:** {summary['total_clauses']}",
            f"- **Red Flags Detected:** {summary['red_flags_detected']}",
            f"- **Verified Clauses:** {summary['verified_clauses']}",
            f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            "",
            "## Clause-by-Clause Review",
            "",
        ]

        for item in audit_result["clauses"]:
            checkbox = "[x]" if item["is_verified"] and not item["has_red_flag"] else "[ ]"
            lines.append(f"- {checkbox} **{item['title']}** (`{item['status_label']}`)")
            lines.append(f"  - *What to Check:* {item['what_to_check']}")
            lines.append(f"  - *Healthy Benchmark:* {item['green_flag_benchmark']}")
            if item["matched_snippets"]:
                lines.append(f"  - *Detected Excerpt:* `\"{item['matched_snippets'][0]}\"`")
            lines.append(f"  - *Polite Question for HR:* \"{item['polite_hr_question']}\"")
            lines.append("")

        lines.extend(["## Summary of Polite Questions to Ask HR", ""])
        for idx, q in enumerate(audit_result.get("hr_clarifying_questions", []), start=1):
            lines.append(f"{idx}. **[{q['priority']}] {q['clause_title']}:** \"{q['question']}\"")

        lines.append("")
        return (
            "\n".join(lines),
            "text/markdown; charset=utf-8",
            "offer_letter_clause_checklist.md",
        )

    if clean_fmt == "json":
        payload = {
            "schema_version": "1.0",
            "schema": "campus-offer-clause-checklist-v1",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            **audit_result,
        }
        return (
            json.dumps(payload, indent=2, ensure_ascii=False),
            "application/json; charset=utf-8",
            "offer_letter_clause_checklist.json",
        )

    raise OfferChecklistError("Export format must be either 'markdown' or 'json'.")
