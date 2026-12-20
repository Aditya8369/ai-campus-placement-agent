from utils.llm_circuit_breaker import CircuitBreaker


def test_circuit_breaker_opens_and_resets():
    cb = CircuitBreaker(failure_threshold=2, recovery_seconds=60.0)
    assert cb.allow_request() is True
    cb.record_failure()
    assert cb.allow_request() is True
    cb.record_failure()
    assert cb.allow_request() is False
    cb.record_success()
    assert cb.allow_request() is True
