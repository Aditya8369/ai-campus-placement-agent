"""Tests for utils.pitch_suggestion_grounding."""

import unittest

from utils.pitch_suggestion_grounding import (
    GroundedPitchFeedback,
    check_pitch_suggestions_against_facts,
)


class TestPitchSuggestionGrounding(unittest.TestCase):
    """Unit tests for distinguishing pitch suggestions from student facts."""

    def test_grounded_claims_and_ungrounded_claims_are_separated(self):
        student = "I am a CS student who built a Flask API with PostgreSQL."
        suggestion = "I am a CS student who built a Flask API with PostgreSQL and Kubernetes."
        res = check_pitch_suggestions_against_facts(
            student_text=student,
            suggested_wording=suggestion,
            candidate_claims=["Flask", "PostgreSQL", "Kubernetes"],
        )
        self.assertIsInstance(res, GroundedPitchFeedback)
        self.assertEqual(res.student_facts_used, ["Flask", "PostgreSQL"])
        self.assertEqual(res.ungrounded_claims, ["Kubernetes"])
        self.assertTrue(res.has_ungrounded_claims)
        self.assertIn("AI Wording Suggestion", res.suggestion_label)


if __name__ == "__main__":
    unittest.main()
