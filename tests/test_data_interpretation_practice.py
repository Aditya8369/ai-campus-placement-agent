from utils.data_interpretation_practice import check_di_answer, get_di_questions


def test_di_practice():
    assert len(get_di_questions()) >= 2
    assert check_di_answer("di-growth", 25.0) is True
    assert check_di_answer("di-ratio", 50.0) is False
