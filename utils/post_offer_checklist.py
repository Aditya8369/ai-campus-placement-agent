"""Private post-offer document readiness checklist helpers."""

from __future__ import annotations

from typing import Dict, Iterable, List

REQUIRED_DOCUMENTS: List[str] = [
    "Signed offer letter",
    "Government photo ID",
    "Academic transcripts",
    "Degree or provisional certificate",
    "Passport-size photograph",
    "Bank account details",
]


def evaluate_document_readiness(ready_docs: Iterable[str]) -> Dict[str, object]:
    """Return readiness summary for required post-offer documents."""
    ready = {d.strip() for d in ready_docs if d and d.strip()}
    missing = [d for d in REQUIRED_DOCUMENTS if d not in ready]
    return {"ready": len(missing) == 0, "missing": missing, "completed_count": len(REQUIRED_DOCUMENTS) - len(missing)}
