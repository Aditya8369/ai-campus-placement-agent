"""Source attribution and contribution-status metadata for company hiring claims.

Ensures hiring rounds, eligibility rules, and interview topics are clearly
labeled with their source URL/reference and review date, or marked as
community-contributed / unverified when no official source is provided.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class AttributedClaim:
    """A company hiring claim paired with provenance metadata."""

    claim_text: str
    status: str  # "official_source", "community_contributed", "unverified"
    source_label: str
    source_url: Optional[str]
    review_date: Optional[str]
    disclaimer: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize attributed claim to a JSON-friendly dictionary."""
        return {
            "claim_text": self.claim_text,
            "status": self.status,
            "source_label": self.source_label,
            "source_url": self.source_url,
            "review_date": self.review_date,
            "disclaimer": self.disclaimer,
        }


def build_attributed_claim(
    claim_text: str,
    source_url: Optional[str] = None,
    source_name: Optional[str] = None,
    review_date: Optional[str] = None,
    is_community_contributed: bool = False,
) -> AttributedClaim:
    """Attach source attribution or community/unverified status to a hiring claim."""
    cleaned_claim = (claim_text or "").strip()
    if not cleaned_claim:
        raise ValueError("claim_text must be non-empty.")

    cleaned_url = (source_url or "").strip() or None
    cleaned_name = (source_name or "").strip() or None
    cleaned_date = (review_date or "").strip() or None

    if cleaned_url and cleaned_url.startswith(("https://", "http://")):
        status = "official_source"
        label = cleaned_name or "Referenced Source"
        disclaimer = "Information attributed to the linked public source; not an official endorsement."
    elif is_community_contributed:
        status = "community_contributed"
        label = cleaned_name or "Community Contributed"
        disclaimer = "Community-contributed guidance; verify directly with the company or placement cell."
    else:
        status = "unverified"
        label = "Unverified"
        disclaimer = "No authoritative source provided; treat as general preparation guidance."

    return AttributedClaim(
        claim_text=cleaned_claim,
        status=status,
        source_label=label,
        source_url=cleaned_url if status == "official_source" else None,
        review_date=cleaned_date,
        disclaimer=disclaimer,
    )
