"""
Tests for non-drag application stage movement (Issue #1606).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.application_stage_mover import ApplicationStageMover


def test_dropdown_and_keyboard_step_stage_movement():
    mover = ApplicationStageMover()
    mover.register_application("app_1", "Google", "SWE", stage="Saved")

    res_next = mover.move_step("app_1", "next")
    assert res_next["success"] is True
    assert res_next["changed"] is True
    assert res_next["application"]["stage"] == "Applied"
    assert "Moved Google from Saved to Applied" in res_next["announcement"]

    res_jump = mover.move_to_stage("app_1", "Interview", method="select_menu")
    assert res_jump["success"] is True
    assert res_jump["application"]["stage"] == "Interview"
    assert len(res_jump["application"]["history"]) == 3

    res_prev = mover.move_step("app_1", "prev")
    assert res_prev["success"] is True
    assert res_prev["application"]["stage"] == "Online Assessment"


def test_boundary_and_invalid_stage_handling():
    mover = ApplicationStageMover()
    mover.register_application("app_2", "Amazon", "SDE", stage="Saved")

    prev_err = mover.move_step("app_2", "prev")
    assert prev_err["success"] is False

    bad_stage = mover.move_to_stage("app_2", "NonExistentStage")
    assert bad_stage["success"] is False
    assert "available_stages" in bad_stage


def test_accessible_actions_metadata():
    mover = ApplicationStageMover()
    mover.register_application("app_3", "Microsoft", "PM", stage="Applied")
    actions = mover.get_accessible_actions("app_3")
    assert actions["success"] is True
    assert actions["can_move_prev"] is True
    assert actions["can_move_next"] is True
