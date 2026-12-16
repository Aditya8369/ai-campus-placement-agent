"""Tests for utils.company_claim_attribution."""

import unittest

from utils.company_claim_attribution import AttributedClaim, build_attributed_claim


class TestCompanyClaimAttribution(unittest.TestCase):
    """Unit tests for company hiring claim source attribution."""

    def test_official_source_url_sets_attributed_status_and_disclaimer(self):
        claim = build_attributed_claim(
            "Minimum 7.0 CGPA required for campus drive.",
            source_url="https://careers.example.com/campus",
            source_name="Example Careers",
            review_date="2026-11-01",
        )
        self.assertIsInstance(claim, AttributedClaim)
        self.assertEqual(claim.status, "official_source")
        self.assertEqual(claim.source_label, "Example Careers")
        self.assertEqual(claim.source_url, "https://careers.example.com/campus")
        self.assertIn("not an official endorsement", claim.disclaimer)

    def test_community_contributed_claim_is_labeled_clearly(self):
        claim = build_attributed_claim(
            "Typically includes 2 DSA rounds and 1 system design round.",
            is_community_contributed=True,
        )
        self.assertEqual(claim.status, "community_contributed")
        self.assertEqual(claim.source_label, "Community Contributed")
        self.assertIsNone(claim.source_url)

    def test_unverified_claim_without_source_is_marked_unverified(self):
        claim = build_attributed_claim("May ask behavioral questions.")
        self.assertEqual(claim.status, "unverified")
        self.assertEqual(claim.to_dict()["source_label"], "Unverified")


if __name__ == "__main__":
    unittest.main()
