from utils.api_tradeoffs_practice import get_api_tradeoff, list_api_styles


def test_api_tradeoffs():
    assert "rest" in list_api_styles()
    assert "best_for" in get_api_tradeoff("grpc")
