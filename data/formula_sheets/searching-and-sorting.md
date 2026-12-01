---
slug: searching-and-sorting
topic: Searching and Sorting
category: data_structures
category_label: Basic Data Structures
title: Searching and Sorting — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Binary Search:** Sorted input required; `O(log n)` time; always compute `mid = left + (right - left) // 2` to prevent integer overflow
- **Merge Sort:** Time `O(n log n)` (best/avg/worst); Space `O(n)`; **Stable**
- **Quicksort:** Avg `O(n log n)`, Worst `O(n^2)` (sorted input + bad pivot); Space `O(log n)` avg stack; **Not stable** by default
- **Insertion Sort:** Worst `O(n^2)`, **Best `O(n)`** on nearly sorted inputs; **Stable** & In-place

## Worked Example
Trace Binary Search for target `23` in `[4, 9, 15, 23, 31, 42, 55]` (`0`-indexed `0..6`):

1. `l = 0, r = 6`: `mid = 0 + (6 - 0) // 2 = 3`. `arr[3] == 23` -> Found at index `3` in **1 comparison**!
2. Searching `42` instead: `arr[3] = 23 < 42` sets `l = 4`, then `mid = 5` matches `arr[5] = 42` in **2 comparisons**.

## Common Trap to Avoid
- Applying Binary Search to unsorted data, forgetting Merge Sort uses `O(n)` auxiliary memory, or assuming Quicksort is `O(n log n)` in the **worst case**.
