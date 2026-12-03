---
slug: heaps-and-priority-queues
topic: Heaps and Priority Queues
category: data_structures
category_label: Basic Data Structures
title: Heaps and Priority Queues — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **0-Indexed Array Mapping:** For node at `i`: `left = 2*i + 1`, `right = 2*i + 2`, `parent = (i - 1) // 2`
- **Operations (Binary Heap of `n` elements):** `peek min/max` = `O(1)`; `push` = `O(log n)`; `pop` = `O(log n)`; arbitrary search = `O(n)`
- **Bottom-Up Floyd Build Heap:** Building a heap from an unsorted `n`-element array runs in **`O(n)`** time (not `O(n log n)`)
- **Top-K Pattern:** Finding the `K` largest items uses a **Min-Heap** of size `K` in `O(n log K)` time

## Worked Example
In a 0-indexed min-heap stored as `[4, 9, 6, 15, 12, 8]`, identify the parent of value `12` (index `4`) and the children of value `9` (index `1`).

1. Value `12` is at `i = 4`: `parent = (4 - 1) // 2 = 1` -> value `9` (`4 <= 9 <= 12` holds!).
2. Value `9` is at `i = 1`: `left = 2*1 + 1 = 3` (`15`), `right = 2*1 + 2 = 4` (`12`).

## Common Trap to Avoid
- Using a Max-Heap instead of a size-`K` Min-Heap for `"K largest elements"` streaming problems, or forgetting that `heapify(array)` takes `O(n)` rather than `O(n log n)`.
