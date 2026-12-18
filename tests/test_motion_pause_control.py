"""Tests for utils.motion_pause_control."""

import unittest

from utils.motion_pause_control import MotionPlaybackState


class TestMotionPauseControl(unittest.TestCase):
    """Unit tests for pausing animated or auto-advancing content."""

    def test_reduced_motion_disables_auto_advance_by_default(self):
        state = MotionPlaybackState(prefers_reduced_motion=True)
        self.assertFalse(state.is_playing)
        self.assertEqual(state.to_dict()["toggle_label"], "Resume animations")

    def test_user_can_pause_and_resume_when_reduced_motion_is_off(self):
        state = MotionPlaybackState(prefers_reduced_motion=False)
        self.assertTrue(state.is_playing)
        self.assertFalse(state.toggle_pause())
        self.assertTrue(state.user_paused)
        self.assertTrue(state.toggle_pause())
        self.assertFalse(state.user_paused)


if __name__ == "__main__":
    unittest.main()
