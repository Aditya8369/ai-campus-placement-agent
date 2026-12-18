"""Tests for utils.internship_search_filters."""

import unittest

from utils.internship_search_filters import filter_internships


class TestInternshipSearchFilters(unittest.TestCase):
    """Unit tests for internship search filters."""

    def test_filters_by_role_remote_and_min_stipend(self):
        listings = [
            {"role": "Backend Intern", "location": "Remote", "remote": True, "stipend": 25000},
            {"role": "Backend Intern", "location": "Bengaluru", "remote": False, "stipend": 30000},
            {"role": "Frontend Intern", "location": "Remote", "remote": True, "stipend": 10000},
        ]
        res = filter_internships(listings, role_query="backend", remote_only=True, min_stipend=20000)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["stipend"], 25000)


if __name__ == "__main__":
    unittest.main()
