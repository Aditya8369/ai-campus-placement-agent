---
slug: permutations-and-combinations
topic: Permutations and Combinations
category: quantitative
category_label: Quantitative Aptitude
title: Permutations and Combinations — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Permutations (Order Matters):** `nPr = n! / (n - r)!`
- **Combinations (Selection Only):** `nCr = n! / (r! * (n - r)!)` and `nCr = nC(n - r)`
- **Identical Items:** Arrangements of `n` items with repeats `p, q`: `n! / (p! * q!)`
- **Circular Permutations:** Distinct arrangements around a circle of `n` seats = `(n - 1)!`
- **Complementary Counting:** `Desired cases = Total cases - Unwanted cases` (ideal for "at least one")

## Worked Example
How many distinct ways can the letters of the word `LEADER` be arranged?

1. Total letters `n = 6`, with letter `E` repeated `2` times and all others appearing once.
2. Divide `6!` by `2!`: `720 / 2 = 360`.
3. There are `360` distinct arrangements.

## Common Trap to Avoid
- Do not confuse permutation (`nPr`) with combination (`nCr`), and do not forget to divide by the factorial of repeated identical items (`p!`) when arranging multiset letters or digits.
