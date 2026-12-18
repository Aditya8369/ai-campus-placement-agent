"""Tests for utils.interview_pause_resume."""

import unittest

from utils.interview_pause_resume import PausableInterviewSession


class TestInterviewPauseResume(unittest.TestCase):
    """Unit tests for pausing and continuing mock interviews."""

    def test_pause_saves_progress_and_resume_restores_state(self):
        sess = PausableInterviewSession("iv-10", total_questions=5)
        sess.current_index = 2
        paused = sess.pause("Partial answer for Q3")
        self.assertTrue(paused["is_paused"])
        self.assertEqual(paused["saved_answers_count"], 1)

        resumed = sess.resume()
        self.assertFalse(resumed["is_paused"])
        self.assertEqual(resumed["current_index"], 2)


if __name__ == "__main__":
    unittest.main()
