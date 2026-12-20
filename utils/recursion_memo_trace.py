"""Recursion vs memoization call-count comparison helper."""

from __future__ import annotations

from typing import Dict


def compare_fibonacci_calls(n: int) -> Dict[str, int]:
    """Return value along with naive and memoized recursive call counts."""
    if n < 0:
        raise ValueError("n must be non-negative.")
    naive_calls = 0

    def fib_naive(k: int) -> int:
        nonlocal naive_calls
        naive_calls += 1
        return k if k <= 1 else fib_naive(k - 1) + fib_naive(k - 2)

    memo_calls = 0
    cache: Dict[int, int] = {}

    def fib_memo(k: int) -> int:
        nonlocal memo_calls
        memo_calls += 1
        if k in cache:
            return cache[k]
        res = k if k <= 1 else fib_memo(k - 1) + fib_memo(k - 2)
        cache[k] = res
        return res

    val = fib_memo(n)
    fib_naive(n)
    return {"value": val, "naive_calls": naive_calls, "memo_calls": memo_calls}
