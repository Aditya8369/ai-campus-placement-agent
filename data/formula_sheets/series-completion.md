---
slug: series-completion
topic: Series Completion
category: logical_reasoning
category_label: Logical Reasoning
title: Series Completion — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Difference Ladder:** Compute `1st differences`; if irregular, compute `2nd differences` (arithmetic, squares, cubes)
- **Common Patterns:** Powers `n^2 +/- k`, `n^3 +/- n`, primes (`2, 3, 5, 7, 11, 13, 17`), Fibonacci (`T_n = T_{n-1} + T_{n-2}`)
- **Product + Offset:** `a_n = k * a_{n-1} +/- c` (check ratios when terms grow steeply!)
- **Alternating Sub-Series:** If numbers oscillate up and down, inspect odd positions (`1, 3, 5...`) and even positions (`2, 4, 6...`) separately

## Worked Example
Find the next number in the series: `2, 6, 12, 20, 30, ?`

1. Compute 1st differences: `6-2 = 4`, `12-6 = 6`, `20-12 = 8`, `30-20 = 10`.
2. Notice the difference increases by `+2` each step (`n * (n + 1)` pattern).
3. Next difference = `12`, so `30 + 12 = 42` (`6 * 7`).

## Common Trap to Avoid
- Forcing a single step formula onto an **interleaved alternating series**, missing a simple dual-track sequence.
