import pytest
from flask import Flask

from blueprints.git_simulator import git_simulator_bp
from utils.git_simulator_engine import (
    GitSimulatorError,
    evaluate_git_command_submission,
    load_git_scenarios,
)


@pytest.fixture
def standalone_git_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(git_simulator_bp)
    return test_app


def test_evaluates_canonical_and_equivalent_git_commands():
    res1 = evaluate_git_command_submission(
        scenario_id="soft_reset_last_commit",
        raw_command="$ git reset --soft HEAD~1",
    )
    assert res1["passed"] is True
    assert res1["destructive_warnings"] == []
    assert "Staging Index" in res1["branch_graph_explanation"]

    res2 = evaluate_git_command_submission(
        scenario_id="rebase_onto_upstream_main",
        raw_command="git rebase upstream/main",
    )
    assert res2["passed"] is True
    assert "reapplies them" in res2["branch_graph_explanation"]


def test_flags_destructive_hard_and_force_options_with_safety_warnings():
    hard_reset = evaluate_git_command_submission(
        scenario_id="soft_reset_last_commit",
        raw_command="git reset --hard HEAD~1",
    )
    assert hard_reset["passed"] is False
    assert len(hard_reset["destructive_warnings"]) >= 1
    assert any("--hard" in w["flag"] for w in hard_reset["destructive_warnings"])

    force_push = evaluate_git_command_submission(
        scenario_id="safe_revert_public_commit",
        raw_command="git push --force origin main",
    )
    assert force_push["passed"] is False
    assert any("--force" in w["flag"] for w in force_push["destructive_warnings"])


def test_validation_guards_reject_empty_command_or_unknown_scenario():
    with pytest.raises(GitSimulatorError, match="enter a Git command"):
        evaluate_git_command_submission("soft_reset_last_commit", "   ")

    with pytest.raises(GitSimulatorError, match="Unknown Git workflow scenario"):
        evaluate_git_command_submission("non_existent_git_task", "git status")


def test_git_simulator_blueprint_routes(standalone_git_app):
    client = standalone_git_app.test_client()
    assert len(load_git_scenarios()) >= 6

    page = client.get("/git-simulator")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Git & Open-Source Workflow Command Simulator" in html
    assert "Interactive Git Terminal" in html

    eval_resp = client.post(
        "/api/git-simulator/evaluate",
        json={
            "scenario_id": "cherry_pick_hotfix",
            "command": "git cherry-pick 9f8e7d6",
        },
    )
    assert eval_resp.status_code == 200
    body = eval_resp.get_json()
    assert body["success"] is True
    assert body["passed"] is True
