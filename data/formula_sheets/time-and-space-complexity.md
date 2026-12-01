---
slug: time-and-space-complexity
topic: Time and Space Complexity
category: data_structures
category_label: Basic Data Structures
title: Time and Space Complexity — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Asymptotic Order (`n -> inf`):** `O(1) < O(log n) < O(sqrt(n)) < O(n) < O(n log n) < O(n^2) < O(2^n) < O(n!)`
- **Loop Shortcuts:** Single halving loop (`i *= 2` or `n //= 2`) -> `O(log n)`; geometric sum `n + n/2 + n/4 + ...` -> **`O(n)`**
- **Master Theorem (`T(n) = aT(n/b) + Theta(n^d)`):** `a < b^d => O(n^d)`; `a == b^d => O(n^d log n)`; `a > b^d => O(n^(log_b a))`
- **Space Complexity Rule:** Count auxiliary heap **plus** maximum call-stack depth (`O(n)` for unoptimized recursion over `n` levels)

## Worked Example
Determine the time complexity of `T(n) = 2 * T(n / 2) + O(n)` (Merge Sort recurrence):

1. Identify Master Theorem parameters: `a = 2`, `b = 2`, `d = 1`.
2. Compare `a` with `b^d`: `b^d = 2^1 = 2 == a`.
3. Matching case (`a == b^d`) gives **`O(n^1 * log n) = O(n log n)`**.

## Common Trap to Avoid
- Ignoring recursion stack space when claiming an algorithm is `O(1)` space, or treating two independent loops `O(M)` followed by `O(N)` as `O(M * N)` instead of **`O(M + N)`**.
