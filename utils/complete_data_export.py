"""Complete user-scoped personal data export bundle builder."""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Any, Dict, List


def build_complete_user_data_export(
    user_id: str,
    profile: Dict[str, Any],
    analyses: List[Dict[str, Any]],
    applications: List[Dict[str, Any]],
    interviews: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Assemble a complete, user-scoped JSON data export bundle."""
    return {
        "schema_version": "1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "user_id": str(user_id),
        "profile": copy.deepcopy(profile or {}),
        "analyses": copy.deepcopy(analyses or []),
        "applications": copy.deepcopy(applications or []),
        "interviews": copy.deepcopy(interviews or []),
    }
