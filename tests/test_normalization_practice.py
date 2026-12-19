from utils.normalization_practice import check_normalization_answer, get_normalization_exercises


def test_normalization_practice():
    assert len(get_normalization_exercises()) == 3
    res = check_normalization_answer("3nf-transitive-dependency", "3NF")
    assert res["correct"] is True
