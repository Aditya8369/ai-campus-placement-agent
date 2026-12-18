"""Tests for utils.global_search_index."""

import unittest

from utils.global_search_index import search_global_items


class TestGlobalSearchIndex(unittest.TestCase):
    """Unit tests for global search box filtering."""

    def test_search_matches_title_and_category_case_insensitively(self):
        res = search_global_items("interview")
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["url"], "/interview")
        self.assertEqual(len(search_global_items("practice")), 2)
        self.assertEqual(search_global_items("   "), [])


if __name__ == "__main__":
    unittest.main()
