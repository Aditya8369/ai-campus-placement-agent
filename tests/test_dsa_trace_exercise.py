from utils.dsa_trace_exercise import trace_binary_search


def test_trace_binary_search():
    steps = trace_binary_search([1, 3, 5, 7, 9], 7)
    assert steps[-1]["value"] == 7
    assert steps[-1]["mid"] == 3
