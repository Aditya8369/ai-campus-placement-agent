"""Tests for utils.error_page_navigation."""

import unittest

from utils.error_page_navigation import ErrorPageViewModel, build_error_page_view_model


class TestErrorPageNavigation(unittest.TestCase):
    """Unit tests for error page navigation and safe messaging."""

    def test_404_authenticated_provides_dashboard_and_secondary_links(self):
        vm = build_error_page_view_model(404, is_authenticated=True)
        self.assertIsInstance(vm, ErrorPageViewModel)
        self.assertEqual(vm.status_code, 404)
        self.assertEqual(vm.primary_action_url, "/dashboard")
        self.assertTrue(len(vm.secondary_links) >= 1)

    def test_500_unauthenticated_links_to_home_without_internal_details(self):
        vm = build_error_page_view_model(500, is_authenticated=False)
        self.assertEqual(vm.primary_action_url, "/")
        self.assertNotIn("Traceback", vm.message)
        self.assertNotIn(".py", vm.message)


if __name__ == "__main__":
    unittest.main()
