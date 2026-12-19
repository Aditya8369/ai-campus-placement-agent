from utils.ppo_checklist import DEFAULT_PPO_ITEMS, calculate_ppo_progress


def test_calculate_ppo_progress():
    res = calculate_ppo_progress(DEFAULT_PPO_ITEMS[:3])
    assert res["completed_count"] == 3
    assert res["percent"] == 50.0
    assert len(res["remaining"]) == 3
