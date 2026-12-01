---
slug: arrays-and-strings
topic: Arrays and Strings
category: data_structures
category_label: Basic Data Structures
title: Arrays and Strings — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Core Complexities:** Index access `O(1)`; middle insert/delete `O(n)`; contiguous memory `base + i * sizeof(T)`
- **Two-Pointer Technique:** Shrink sorted pair / palindrome windows in `O(n)` time and `O(1)` extra space
- **Sliding Window:** Track subarrays with sums or distinct counts in `O(n)` instead of `O(n^2)` nested loops
- **Prefix Sum Identity:** Subarray sum `sum(l..r) = prefix[r + 1] - prefix[l]` in `O(1)` query time after `O(n)` build

## Worked Example
Given array `nums = [2, 5, 1, 7, 3]`, compute the sum of subarray indices `1..3` (`[5, 1, 7]`) using prefix sums.

1. Build prefix array starting with `0`: `P = [0, 2, 7, 8, 15, 18]`.
2. Query `sum(1..3) = P[3 + 1] - P[1] = P[4] - P[1]`.
3. `15 - 2 = 13` (matches `5 + 1 + 7 = 13`).

## Common Trap to Avoid
- Building strings inside a loop with repeated `s += ch` in languages with immutable strings (Java/Python), causing `O(n^2)` total copies instead of `O(n)` via `StringBuilder` or `''.join(...)`.
