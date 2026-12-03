---
slug: linked-lists
topic: Linked Lists
category: data_structures
category_label: Basic Data Structures
title: Linked Lists — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Complexities (Singly Linked List):** Head insert/delete `O(1)`; search/index-k lookup `O(n)`; tail insert `O(1)` only if tail pointer exists
- **Floyd's Slow/Fast Pointers:** Move `slow` 1 step and `fast` 2 steps — detects cycles (`slow == fast`) in `O(1)` space and locates the middle node in 1 pass
- **In-Place Reversal Pointer Dance:** Track `prev = null`, `curr = head`; loop saving `nxt = curr.next`, pointing `curr.next = prev`, advancing both
- **Dummy Sentinel Node:** Attach `dummy -> head` to handle empty list or head deletion cleanly without edge-case branches

## Worked Example
Trace finding the middle node of `10 -> 20 -> 30 -> 40 -> 50` using slow/fast pointers:

1. Start `slow = 10`, `fast = 10`.
2. Step 1: `slow = 20`, `fast = 30`.
3. Step 2: `slow = 30`, `fast = 50`. Since `fast.next == null`, stop -> middle is `30`.

## Common Trap to Avoid
- Overwriting `curr.next = prev` **before** saving `nxt = curr.next`, which loses the remainder of the linked list immediately.
