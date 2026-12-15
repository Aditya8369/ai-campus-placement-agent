"""Tests for utils.negated_skill_filter."""

import unittest

from utils.negated_skill_filter import (
    NegationFilterReport,
    analyze_resume_skills_with_negation,
    extract_claimed_skills_excluding_negations,
    filter_negated_skills,
)


class TestNegatedSkillFilter(unittest.TestCase):
    """Unit tests for negation-aware resume skill extraction."""

    def test_negated_skills_are_not_treated_as_claimed(self):
        resume = (
            "Proficient in Python and SQL. "
            "No experience with Docker or Kubernetes. "
            "Have not used Terraform in production."
        )
        result = extract_claimed_skills_excluding_negations(
            resume,
            ["Python", "SQL", "Docker", "Kubernetes", "Terraform"],
        )
        self.assertEqual(result["claimed"], ["Python", "SQL"])
        self.assertEqual(result["negated"], ["Docker", "Kubernetes", "Terraform"])

    def test_contrast_clause_preserves_positive_skill(self):
        resume = "No prior experience with AWS, but proficient in Python and PostgreSQL."
        result = extract_claimed_skills_excluding_negations(
            resume,
            ["AWS", "Python", "PostgreSQL"],
        )
        self.assertEqual(result["claimed"], ["Python", "PostgreSQL"])
        self.assertEqual(result["negated"], ["AWS"])

    def test_without_and_unfamiliar_with_cues(self):
        resume = (
            "Built REST APIs with Flask. "
            "Without any experience in GraphQL. "
            "Unfamiliar with Rust."
        )
        result = extract_claimed_skills_excluding_negations(
            resume,
            ["Flask", "GraphQL", "Rust"],
        )
        self.assertEqual(result["claimed"], ["Flask"])
        self.assertEqual(result["negated"], ["GraphQL", "Rust"])

    def test_positive_mention_elsewhere_overrides_earlier_negation(self):
        resume = (
            "Previously had no experience with React. "
            "Later built three production dashboards using React and TypeScript."
        )
        result = extract_claimed_skills_excluding_negations(
            resume,
            ["React", "TypeScript"],
        )
        self.assertEqual(result["claimed"], ["React", "TypeScript"])
        self.assertEqual(result["negated"], [])

    def test_excluding_and_except_cues(self):
        resume = "Experienced in all backend tools excluding Ruby and PHP."
        result = extract_claimed_skills_excluding_negations(
            resume,
            ["Ruby", "PHP"],
        )
        self.assertEqual(result["claimed"], [])
        self.assertEqual(result["negated"], ["Ruby", "PHP"])

    def test_boundary_matching_avoids_partial_word_false_positives(self):
        resume = "No experience with C, but strong background in C++ and CSS."
        result = extract_claimed_skills_excluding_negations(
            resume,
            ["C", "C++", "CSS"],
        )
        self.assertEqual(result["claimed"], ["C++", "CSS"])
        self.assertEqual(result["negated"], ["C"])

    def test_empty_inputs_return_empty_lists(self):
        self.assertEqual(
            extract_claimed_skills_excluding_negations("", ["Python"]),
            {"claimed": [], "negated": []},
        )
        self.assertEqual(
            extract_claimed_skills_excluding_negations("Python", []),
            {"claimed": [], "negated": []},
        )

    def test_deduplicates_candidate_skills_case_insensitively(self):
        resume = "Python developer with no Java experience."
        result = extract_claimed_skills_excluding_negations(
            resume,
            ["Python", "python", "Java", "JAVA"],
        )
        self.assertEqual(result["claimed"], ["Python"])
        self.assertEqual(result["negated"], ["Java"])

    def test_analyze_returns_detailed_report(self):
        resume = "Skilled in Git; never used Ansible."
        report = analyze_resume_skills_with_negation(resume, ["Git", "Ansible"])
        self.assertIsInstance(report, NegationFilterReport)
        self.assertEqual(report.claimed, ["Git"])
        self.assertEqual(report.negated, ["Ansible"])
        self.assertEqual(len(report.details), 2)
        neg_detail = [d for d in report.details if d.skill == "Ansible"][0]
        self.assertTrue(neg_detail.is_negated)
        self.assertTrue(bool(neg_detail.reason))

    def test_filter_negated_skills_convenience_function(self):
        resume = "Proficient in Go. Lacking experience with Scala."
        self.assertEqual(filter_negated_skills(resume, ["Go", "Scala"]), ["Go"])

    def test_summarize_negation_report_formats_counts(self):
        from utils.negated_skill_filter import summarize_negation_report

        resume = "Proficient in Python. No experience with Docker."
        report = analyze_resume_skills_with_negation(resume, ["Python", "Docker"])
        summary = summarize_negation_report(report)
        self.assertIn("Claimed (1): Python", summary)
        self.assertIn("Negated (1): Docker", summary)

    def test_csharp_and_cpp_boundaries_do_not_collide_with_c(self):
        resume = "No experience with C, but experienced in C# and C++."
        result = extract_claimed_skills_excluding_negations(resume, ["C", "C#", "C++"])
        self.assertEqual(result["claimed"], ["C#", "C++"])
        self.assertEqual(result["negated"], ["C"])

    def test_non_skill_section_header_is_skipped(self):
        resume = "Desired Skills:\nPython\nExperienced in SQL."
        result = extract_claimed_skills_excluding_negations(resume, ["Python", "SQL"])
        self.assertEqual(result["claimed"], ["Python", "SQL"])


if __name__ == "__main__":
    unittest.main()
