"""Tests for utils.keyword_highlight_matcher."""

import unittest

from utils.keyword_highlight_matcher import find_keyword_highlight_spans


class TestKeywordHighlightMatcher(unittest.TestCase):
    """Unit tests for punctuation- and hyphen-aware keyword highlighting."""

    def test_matches_hyphenated_and_spaced_variants_without_partial_word_hits(self):
        resume = "Built full-stack and full stack apps. Not a stacker."
        spans = find_keyword_highlight_spans(resume, "full-stack")
        matched_texts = [s[2] for s in spans]
        self.assertEqual(matched_texts, ["full-stack", "full stack"])

    def test_matches_punctuated_terms_like_nodejs_and_cicd(self):
        resume = "Deployed Node.js services via CI/CD pipelines."
        self.assertEqual([s[2] for s in find_keyword_highlight_spans(resume, "Node.js")], ["Node.js"])
        self.assertEqual([s[2] for s in find_keyword_highlight_spans(resume, "CI/CD")], ["CI/CD"])


if __name__ == "__main__":
    unittest.main()
