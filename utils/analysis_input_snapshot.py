"""Input version snapshot helpers to tie analysis results to submitted inputs.

Prevents stale or mismatched results when a student edits their resume text,
job description, target role, or target company while an analysis is in flight.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class AnalysisInputSnapshot:
    """Immutable snapshot of the exact inputs submitted for an analysis run."""

    version_id: str
    resume_hash: str
    jd_hash: str
    target_role: str
    target_company: str
    resume_char_count: int
    jd_char_count: int
    resume_preview: str
    created_at: float

    def to_dict(self) -> Dict[str, Any]:
        """Serialize snapshot metadata for storage and UI display."""
        return {
            "version_id": self.version_id,
            "resume_hash": self.resume_hash,
            "jd_hash": self.jd_hash,
            "target_role": self.target_role,
            "target_company": self.target_company,
            "resume_char_count": self.resume_char_count,
            "jd_char_count": self.jd_char_count,
            "resume_preview": self.resume_preview,
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class SnapshotComparison:
    """Result of comparing a stored result snapshot against current form inputs."""

    is_stale: bool
    changed_fields: List[str] = field(default_factory=list)
    warning_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize comparison result for API or UI consumption."""
        return {
            "is_stale": self.is_stale,
            "changed_fields": list(self.changed_fields),
            "warning_message": self.warning_message,
        }


def _sha256_text(text: str) -> str:
    """Return a deterministic SHA-256 hex digest for normalized text."""
    normalized = (text or "").replace("\r\n", "\n").strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _build_preview(text: str, max_len: int = 120) -> str:
    """Return a compact single-line preview of the submitted resume text."""
    collapsed = " ".join((text or "").split())
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 3].rstrip() + "..."


def create_input_snapshot(
    resume_text: str,
    job_description: str = "",
    target_role: str = "",
    target_company: str = "",
    created_at: Optional[float] = None,
) -> AnalysisInputSnapshot:
    """Create an immutable versioned snapshot of the submitted analysis inputs."""
    clean_resume = (resume_text or "").replace("\r\n", "\n").strip()
    clean_jd = (job_description or "").replace("\r\n", "\n").strip()
    clean_role = (target_role or "").strip()
    clean_company = (target_company or "").strip()

    resume_hash = _sha256_text(clean_resume)
    jd_hash = _sha256_text(clean_jd)

    composite = json.dumps(
        {
            "resume_hash": resume_hash,
            "jd_hash": jd_hash,
            "target_role": clean_role.lower(),
            "target_company": clean_company.lower(),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    version_id = hashlib.sha256(composite.encode("utf-8")).hexdigest()[:16]

    return AnalysisInputSnapshot(
        version_id=version_id,
        resume_hash=resume_hash,
        jd_hash=jd_hash,
        target_role=clean_role,
        target_company=clean_company,
        resume_char_count=len(clean_resume),
        jd_char_count=len(clean_jd),
        resume_preview=_build_preview(clean_resume),
        created_at=float(created_at if created_at is not None else time.time()),
    )


def compare_snapshot_with_current_inputs(
    snapshot: AnalysisInputSnapshot,
    current_resume_text: str,
    current_job_description: str = "",
    current_target_role: str = "",
    current_target_company: str = "",
) -> SnapshotComparison:
    """Check whether current form inputs differ from the snapshot used for a result."""
    current = create_input_snapshot(
        resume_text=current_resume_text,
        job_description=current_job_description,
        target_role=current_target_role,
        target_company=current_target_company,
        created_at=snapshot.created_at,
    )

    changed: List[str] = []
    if current.resume_hash != snapshot.resume_hash:
        changed.append("resume_text")
    if current.jd_hash != snapshot.jd_hash:
        changed.append("job_description")
    if current.target_role.lower() != snapshot.target_role.lower():
        changed.append("target_role")
    if current.target_company.lower() != snapshot.target_company.lower():
        changed.append("target_company")

    if not changed:
        return SnapshotComparison(is_stale=False, changed_fields=[], warning_message="")

    joined = ", ".join(changed)
    warning = (
        f"This result was generated for an earlier input version ({snapshot.version_id}). "
        f"Modified since submission: {joined}."
    )
    return SnapshotComparison(is_stale=True, changed_fields=changed, warning_message=warning)


def attach_input_snapshot_to_result(
    analysis_result: Dict[str, Any],
    snapshot: AnalysisInputSnapshot,
) -> Dict[str, Any]:
    """Attach input version metadata to an analysis result payload."""
    enriched = dict(analysis_result or {})
    enriched["input_snapshot"] = snapshot.to_dict()
    enriched["analyzed_target"] = {
        "role": snapshot.target_role or "Unspecified",
        "company": snapshot.target_company or "Unspecified",
        "version_id": snapshot.version_id,
    }
    return enriched


def format_snapshot_label(snapshot: AnalysisInputSnapshot) -> str:
    """Return a concise human-readable label showing role, company, and version."""
    role = snapshot.target_role or "General Role"
    company = snapshot.target_company or "Any Company"
    return f"{role} @ {company} (v:{snapshot.version_id[:8]})"


class InputSnapshotRegistry:
    """In-memory registry mapping analysis IDs to their submitted input snapshots."""

    def __init__(self) -> None:
        self._snapshots: Dict[str, AnalysisInputSnapshot] = {}

    def register(self, analysis_id: str, snapshot: AnalysisInputSnapshot) -> None:
        """Associate an analysis_id with its exact input snapshot."""
        if not analysis_id or not str(analysis_id).strip():
            raise ValueError("analysis_id must be a non-empty string.")
        self._snapshots[str(analysis_id).strip()] = snapshot

    def get(self, analysis_id: str) -> Optional[AnalysisInputSnapshot]:
        """Retrieve the snapshot associated with an analysis_id, if present."""
        if not analysis_id:
            return None
        return self._snapshots.get(str(analysis_id).strip())

    def check_staleness(
        self,
        analysis_id: str,
        current_resume_text: str,
        current_job_description: str = "",
        current_target_role: str = "",
        current_target_company: str = "",
    ) -> Optional[SnapshotComparison]:
        """Compare stored snapshot for analysis_id against current form inputs."""
        snapshot = self.get(analysis_id)
        if snapshot is None:
            return None
        return compare_snapshot_with_current_inputs(
            snapshot=snapshot,
            current_resume_text=current_resume_text,
            current_job_description=current_job_description,
            current_target_role=current_target_role,
            current_target_company=current_target_company,
        )
