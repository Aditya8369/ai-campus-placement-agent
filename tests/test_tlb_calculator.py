from utils.tlb_calculator import calculate_emat


def test_calculate_emat():
    assert calculate_emat(0.9, 10, 100) == 120.0
