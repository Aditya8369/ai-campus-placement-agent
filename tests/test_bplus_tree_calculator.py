from utils.bplus_tree_calculator import calculate_bplus_fanout


def test_calculate_bplus_fanout():
    res = calculate_bplus_fanout(4096, 8, 8)
    assert res["max_keys"] == 255
    assert res["max_pointers"] == 256
