"""TCP congestion-control (slow start + AIMD) simulation helper."""

from __future__ import annotations

from typing import List


def simulate_cwnd(rounds: int, *, ssthresh: int = 8, loss_round: int | None = None) -> List[int]:
    """Simulate cwnd values (in MSS) across RTT rounds."""
    cwnd = 1
    history: List[int] = []
    for r in range(1, max(0, rounds) + 1):
        history.append(cwnd)
        if loss_round is not None and r == loss_round:
            ssthresh = max(1, cwnd // 2)
            cwnd = 1
        elif cwnd < ssthresh:
            cwnd *= 2
        else:
            cwnd += 1
    return history
