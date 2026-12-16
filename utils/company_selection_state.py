"""Session-scoped company selection persistence across preparation pages.

Ensures that selecting a target company persists across related preparation
pages (profiles, checklists, interview prep) and clears stale data cleanly
when the user switches or resets the selected company.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.parse import urlencode


@dataclass
class CompanySelectionState:
    """Tracks the active company selection for a student's preparation session."""

    company_id: Optional[str] = None
    company_name: Optional[str] = None
    role_filter: Optional[str] = None

    def select_company(
        self,
        company_id: str,
        company_name: str,
        role_filter: Optional[str] = None,
    ) -> None:
        """Set or switch the active company, clearing stale role filters if changed."""
        cleaned_id = (company_id or "").strip()
        cleaned_name = (company_name or "").strip()
        if not cleaned_id or not cleaned_name:
            raise ValueError("company_id and company_name must be non-empty.")

        if self.company_id != cleaned_id:
            self.role_filter = (role_filter or "").strip() or None
        elif role_filter is not None:
            self.role_filter = role_filter.strip() or None

        self.company_id = cleaned_id
        self.company_name = cleaned_name

    def clear(self) -> None:
        """Clear the active company selection."""
        self.company_id = None
        self.company_name = None
        self.role_filter = None

    def build_navigation_url(self, base_path: str) -> str:
        """Append active company parameters to a related preparation page URL."""
        if not self.company_id:
            return base_path
        params: Dict[str, str] = {"company": self.company_id}
        if self.role_filter:
            params["role"] = self.role_filter
        separator = "&" if "?" in base_path else "?"
        return f"{base_path}{separator}{urlencode(params)}"

    def to_dict(self) -> Dict[str, Any]:
        """Serialize selection state for session storage or UI display."""
        return {
            "company_id": self.company_id,
            "company_name": self.company_name,
            "role_filter": self.role_filter,
            "has_selection": bool(self.company_id),
        }
