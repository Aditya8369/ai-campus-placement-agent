---
slug: stacks-and-queues
topic: Stacks and Queues
category: data_structures
category_label: Basic Data Structures
title: Stacks and Queues — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Stack (`LIFO`):** Last-In, First-Out (`push`, `pop`, `peek` all `O(1)`): ideal for DFS, balanced parentheses, undo history, postfix/prefix evaluation
- **Queue (`FIFO`):** First-In, First-Out (`enqueue`, `dequeue` all `O(1)`): ideal for BFS, CPU scheduling, rate limiters
- **Circular Array Queue Size:** `count = (rear - front + capacity) % capacity`; full when `(rear + 1) % capacity == front` (1 slot sentinel) or tracked by `size`
- **Two-Stack Queue:** Amortized `O(1)` `dequeue` by transferring elements from `inbox` to `outbox` only when `outbox` is empty

## Worked Example
Evaluate postfix (Reverse Polish) expression `5 3 2 * + 4 -` using a stack:

1. Push `5`, `3`, `2`.
2. Encounter `*`: pop `2` and `3`, push `3 * 2 = 6` -> stack `[5, 6]`.
3. Encounter `+`: pop `6` and `5`, push `5 + 6 = 11` -> stack `[11]`.
4. Push `4`, encounter `-`: pop `4` and `11`, compute `11 - 4 = 7`. Final result = **`7`**.

## Common Trap to Avoid
- Reversing operand order in postfix subtraction/division: the **first** popped value is the right operand (`b`) and the **second** popped value is the left operand (`a`), so compute `a - b` (never `b - a`)!
