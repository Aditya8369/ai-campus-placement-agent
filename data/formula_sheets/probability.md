---
slug: probability
topic: Probability
category: quantitative
category_label: Quantitative Aptitude
title: Probability — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Classical Definition:** `P(E) = Favorable outcomes / Total equally likely outcomes`, with `0 <= P(E) <= 1`
- **Complement Rule:** `P(not E) = 1 - P(E)` (fastest method for "at least one")
- **Union (Addition Rule):** `P(A or B) = P(A) + P(B) - P(A and B)`
- **Independent Events:** `P(A and B) = P(A) * P(B)`
- **Conditional Probability:** `P(A | B) = P(A and B) / P(B)` for `P(B) > 0`

## Worked Example
Two fair 6-sided dice are rolled together. What is the probability that the sum is `9`?

1. Total equally likely outcomes = `6 * 6 = 36`.
2. Pairs summing to `9`: `(3, 6), (4, 5), (5, 4), (6, 3)` -> `4` outcomes.
3. Probability = `4 / 36 = 1 / 9`.

## Common Trap to Avoid
- Treating ordered outcomes like `(3, 6)` and `(6, 3)` as one single outcome on two distinct dice, or subtracting `P(A and B)` improperly when events are not mutually exclusive.
