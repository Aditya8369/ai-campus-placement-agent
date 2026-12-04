---
slug: venn-diagrams
topic: Venn Diagrams
category: logical_reasoning
category_label: Logical Reasoning
title: Venn Diagrams — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Two-Set Formula:** `n(A u B) = n(A) + n(B) - n(A n B)`
- **Exactly One of Two:** `n(A) + n(B) - 2 * n(A n B)`
- **Three-Set Formula:** `n(A u B u C) = n(A) + n(B) + n(C) - n(A n B) - n(B n C) - n(A n C) + n(A n B n C)`
- **Total Universe Rule:** `Total = n(A u B u C) + n(Neither)`
- **Inside-Out Filling:** Always fill the innermost center (`A n B n C`) first, then subtract to find `exactly 2`, then `only 1`

## Worked Example
In a class of `60` students, `35` know Python, `28` know SQL, and `8` know neither. How many know **both** Python and SQL?

1. Students knowing at least one: `n(P u S) = 60 - 8 = 52`.
2. Apply two-set formula: `52 = 35 + 28 - n(P n S) = 63 - n(P n S)`.
3. `n(P n S) = 63 - 52 = 11` students know both.

## Common Trap to Avoid
- Mixing up `"Python only"` vs `"Python"` (total circle) — remember `"students who know Python"` includes those in the overlap unless `"only"` is explicitly stated.
