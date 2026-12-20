from utils.recursion_memo_trace import compare_fibonacci_calls


def test_compare_fibonacci_calls():
    res = compare_fibonacci_calls(8)
    assert res["value"] == 21
    assert res["memo_calls"] < res["naive_calls"]
