---
slug: hash-tables
topic: Hash Tables
category: data_structures
category_label: Basic Data Structures
title: Hash Tables — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Complexities:** Average `insert`, `search`, `delete` = `O(1)` when load factor `alpha = n / m` stays bounded; worst-case all keys colliding = `O(n)`
- **Load Factor:** `alpha = (stored keys) / (bucket table size)`; triggers rehashing to `2x` table size when threshold is exceeded
- **Collision Strategies:** Separate chaining (linked list / balanced bucket) vs Open addressing (linear probing, quadratic probing, double hashing)
- **Clustering Distinction:** Linear probing causes **primary clustering**; double hashing minimizes clustering

## Worked Example
A hash table has `m = 10` buckets using `h(k) = k mod 10` and open addressing with linear probing. Insert `[23, 43, 13]` in order.

1. `h(23) = 3` -> placed at index `3`.
2. `h(43) = 3` (occupied!) -> probes `(3 + 1) mod 10 = 4` -> placed at index `4`.
3. `h(13) = 3` (occupied, `4` occupied!) -> placed at index `5`.

## Common Trap to Avoid
- Assuming Hash Tables maintain key order or always guarantee `O(1)` worst-case latency even under hash collisions, or deleting an open-addressing entry without a `TOMBSTONE` marker (breaking subsequent probes).
