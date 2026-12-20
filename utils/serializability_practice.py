"""Transaction conflict-serializability checker and practice helpers."""

from __future__ import annotations

from typing import Dict, List, Set, Tuple


def is_conflict_serializable(operations: List[Tuple[str, str, str]]) -> Dict[str, object]:
    """Check conflict-serializability for (txn, op_type['R'|'W'], item) schedules."""
    txns: Set[str] = {t for t, _, _ in operations}
    edges: Dict[str, Set[str]] = {t: set() for t in txns}
    for i in range(len(operations)):
        t1, op1, item1 = operations[i]
        for j in range(i + 1, len(operations)):
            t2, op2, item2 = operations[j]
            if t1 != t2 and item1 == item2 and ("W" in (op1.upper(), op2.upper())):
                edges[t1].add(t2)

    state: Dict[str, int] = {t: 0 for t in txns}  # 0=unvisited, 1=visiting, 2=done

    def has_cycle(node: str) -> bool:
        state[node] = 1
        for nxt in edges[node]:
            if state[nxt] == 1 or (state[nxt] == 0 and has_cycle(nxt)):
                return True
        state[node] = 2
        return False

    cycle = any(state[t] == 0 and has_cycle(t) for t in sorted(txns))
    return {
        "serializable": not cycle,
        "precedence_graph": {k: sorted(v) for k, v in sorted(edges.items())},
    }
