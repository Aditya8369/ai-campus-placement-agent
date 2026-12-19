from utils.peer_mock_rotation import generate_rotation_schedule


def test_generate_rotation_schedule_even():
    sched = generate_rotation_schedule(["A", "B", "C", "D"], rounds=3)
    assert len(sched) == 3
    assert all(len(r) == 2 for r in sched)
