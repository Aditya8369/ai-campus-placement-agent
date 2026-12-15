"""Tests for utils.skill_case_normalizer."""

import unittest

from utils.skill_case_normalizer import (
    SkillComparisonResult,
    choose_preferred_spelling,
    compare_skills_case_insensitive,
    count_skill_frequencies_case_insensitive,
    deduplicate_skills_case_insensitive,
    merge_skill_lists_case_insensitive,
    normalize_skill_key,
)


class TestSkillCaseNormalizer(unittest.TestCase):
    """Unit tests for case-insensitive skill deduplication and comparison."""

    def test_deduplicate_removes_case_duplicates_and_uses_canonical_casing(self):
        skills = ["javascript", "JavaScript", "JAVASCRIPT", "python", "Python", "sql", "SQL"]
        result = deduplicate_skills_case_insensitive(skills)
        self.assertEqual(result, ["JavaScript", "Python", "SQL"])

    def test_deduplicate_preserves_first_spelling_when_canonical_disabled(self):
        skills = ["javascript", "JavaScript", "myCustomLib", "MYCUSTOMLIB"]
        result = deduplicate_skills_case_insensitive(skills, use_canonical_casing=False)
        self.assertEqual(result, ["javascript", "myCustomLib"])

    def test_deduplicate_collapses_extra_whitespace_and_skips_empty(self):
        skills = ["", "   ", "  rest   api  ", "REST API", None]
        result = deduplicate_skills_case_insensitive(skills)
        self.assertEqual(result, ["REST API"])

    def test_normalize_skill_key_handles_nodejs_alias(self):
        self.assertEqual(normalize_skill_key("NodeJS"), "node.js")
        self.assertEqual(normalize_skill_key("Node.js"), "node.js")

    def test_choose_preferred_spelling_prefers_mixed_case_for_unknown_skill(self):
        self.assertEqual(choose_preferred_spelling("fastapi_ext", "FastAPI_Ext"), "FastAPI_Ext")
        self.assertEqual(choose_preferred_spelling("CustomTool", "customtool"), "CustomTool")

    def test_merge_skill_lists_deduplicates_across_lists(self):
        merged = merge_skill_lists_case_insensitive(
            ["Python", "docker"],
            ["python", "DOCKER", "Kubernetes"],
        )
        self.assertEqual(merged, ["Python", "Docker", "Kubernetes"])

    def test_compare_skills_case_insensitive_matches_despite_casing(self):
        comparison = compare_skills_case_insensitive(
            resume_skills=["javascript", "python", "docker", "flask"],
            required_skills=["JavaScript", "Python", "Kubernetes"],
        )
        self.assertIsInstance(comparison, SkillComparisonResult)
        self.assertEqual(comparison.matched, ["JavaScript", "Python"])
        self.assertEqual(comparison.missing, ["Kubernetes"])
        self.assertEqual(comparison.extra, ["Docker", "Flask"])
        self.assertEqual(comparison.match_percentage, 66.67)

    def test_compare_skills_empty_required_returns_zero_percentage(self):
        comparison = compare_skills_case_insensitive(["Python"], [])
        self.assertEqual(comparison.matched, [])
        self.assertEqual(comparison.missing, [])
        self.assertEqual(comparison.extra, ["Python"])
        self.assertEqual(comparison.match_percentage, 0.0)

    def test_comparison_to_dict_serialization(self):
        comparison = compare_skills_case_insensitive(["SQL"], ["sql"])
        self.assertEqual(
            comparison.to_dict(),
            {
                "matched": ["SQL"],
                "missing": [],
                "extra": [],
                "match_percentage": 100.0,
            },
        )

    def test_count_skill_frequencies_merges_case_variants(self):
        counts = count_skill_frequencies_case_insensitive(
            ["python", "Python", "PYTHON", "sql", "SQL", "React"]
        )
        self.assertEqual(counts, {"Python": 3, "SQL": 2, "React": 1})

    def test_find_case_duplicates_reports_only_multi_variant_skills(self):
        from utils.skill_case_normalizer import find_case_duplicates

        dups = find_case_duplicates(["JavaScript", "javascript", "Python", "sql", "SQL"])
        self.assertEqual(
            dups,
            {
                "JavaScript": ["JavaScript", "javascript"],
                "SQL": ["sql", "SQL"],
            },
        )

    def test_normalize_skill_groups_deduplicates_within_and_across_categories(self):
        from utils.skill_case_normalizer import normalize_skill_groups

        grouped = {
            "Languages": ["python", "Python", "javascript"],
            "Backend": ["PYTHON", "Flask", "flask"],
        }
        result = normalize_skill_groups(grouped)
        self.assertEqual(
            result,
            {
                "Languages": ["Python", "JavaScript"],
                "Backend": ["Flask"],
            },
        )


if __name__ == "__main__":
    unittest.main()
