---
slug: binary-trees
topic: Binary Trees
category: data_structures
category_label: Basic Data Structures
title: Binary Trees — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Node Bounds at Height `h` (root level `0`):** Max nodes at level `l` = `2^l`; max total nodes in tree of height `h` = `2^(h + 1) - 1`
- **Full / Proper Binary Tree Leaf Identity:** If every internal node has `2` children, `leaves = internal_nodes + 1`
- **DFS Orders:** Preorder (`Root-L-R`), Inorder (`L-Root-R`), Postorder (`L-R-Root`); Level-Order uses a FIFO Queue (`BFS`)
- **Minimum Height for `N` Nodes:** `floor(log2(N))`

## Worked Example
A full binary tree (every internal node has exactly `2` children) has `15` internal nodes. How many leaf nodes does it have?

1. Apply full binary tree identity: `Leaves L = Internal I + 1`.
2. `L = 15 + 1 = 16` leaf nodes (total nodes = `31`).

## Common Trap to Avoid
- Off-by-one confusion between **height counted by edges** (`root = 0`, single node height `0`) vs **height counted by nodes / levels** (`root = 1`, max nodes `2^h - 1`). Always confirm convention in the problem statement.
