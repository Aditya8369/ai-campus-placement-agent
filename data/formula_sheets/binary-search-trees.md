---
slug: binary-search-trees
topic: Binary Search Trees
category: data_structures
category_label: Basic Data Structures
title: Binary Search Trees — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **BST Invariant:** Every key in `node.left` is strictly `< node.val`, and every key in `node.right` is `> node.val` (global subtree property, not just immediate child!)
- **Inorder Traversal Property:** `Left -> Root -> Right` of a valid BST produces elements in **strictly ascending sorted order**
- **Complexities:** Balanced BST (`AVL` / `Red-Black`) search/insert/delete `O(log n)`; skewed BST worst-case `O(n)`
- **Preorder + Inorder Unique Tree:** Knowing inorder + either preorder or postorder reconstructs a unique binary tree (unique values)

## Worked Example
Check whether inserting keys `[50, 30, 70, 20, 40]` in order yields a valid BST and what its inorder traversal outputs.

1. `50` is root; `30` (`<50`) goes left; `70` (`>50`) goes right.
2. `20` goes left of `30`; `40` goes right of `30` (and stays `<50`).
3. Inorder traversal (`Left-Root-Right`): `[20, 30, 40, 50, 70]` — sorted ascending confirms BST invariant holds.

## Common Trap to Avoid
- Checking only `left.val < node.val < right.val` locally during BST validation — a right child's left descendant could exceed an ancestor unless min/max `(low, high)` bounds are propagated recursively.
