"""Tests for utils.company_selection_state."""

import unittest

from utils.company_selection_state import CompanySelectionState


class TestCompanySelectionState(unittest.TestCase):
    """Unit tests for preserving selected company across preparation pages."""

    def test_select_and_build_navigation_url_preserves_company_across_pages(self):
        state = CompanySelectionState()
        state.select_company("acme", "Acme Corp", role_filter="SDE-1")
        self.assertEqual(
            state.build_navigation_url("/checklist"),
            "/checklist?company=acme&role=SDE-1",
        )
        self.assertEqual(
            state.build_navigation_url("/prep?tab=rounds"),
            "/prep?tab=rounds&company=acme&role=SDE-1",
        )

    def test_switching_company_clears_stale_role_filter(self):
        state = CompanySelectionState()
        state.select_company("acme", "Acme Corp", role_filter="SDE-1")
        state.select_company("globex", "Globex")
        self.assertEqual(state.company_id, "globex")
        self.assertIsNone(state.role_filter)

    def test_clear_resets_selection_and_url(self):
        state = CompanySelectionState()
        state.select_company("acme", "Acme Corp")
        state.clear()
        self.assertFalse(state.to_dict()["has_selection"])
        self.assertEqual(state.build_navigation_url("/checklist"), "/checklist")


if __name__ == "__main__":
    unittest.main()
