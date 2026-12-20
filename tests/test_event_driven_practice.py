from utils.event_driven_practice import get_event_driven_scenarios


def test_event_driven_scenarios():
    scenarios = get_event_driven_scenarios()
    assert len(scenarios) >= 2
    assert scenarios[0]["id"] == "dlq"
