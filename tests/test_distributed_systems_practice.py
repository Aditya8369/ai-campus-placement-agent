from utils.distributed_systems_practice import check_quorum_overlap, get_distributed_concepts


def test_distributed_systems_practice():
    assert len(get_distributed_concepts()) == 3
    assert check_quorum_overlap(5, 3, 3) is True
    assert check_quorum_overlap(5, 2, 2) is False
