---
slug: direction-sense
topic: Direction Sense
category: logical_reasoning
category_label: Logical Reasoning
title: Direction Sense — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **Turn Rules:** Turning `Right` = `+90 deg` clockwise (`N -> E -> S -> W -> N`); turning `Left` = `90 deg` counter-clockwise (`N -> W -> S -> E -> N`)
- **Net Displacement Vectors:** Maintain `(x, y)` coordinates where North/South adjust `y` and East/West adjust `x`
- **Shortest Distance:** `sqrt(dx^2 + dy^2)`; memorize Pythagorean triples `(3, 4, 5)`, `(5, 12, 13)`, `(8, 15, 17)`
- **Morning / Evening Shadows:** Morning Sun in the East casts shadows **West**; Evening Sun in the West casts shadows **East**

## Worked Example
A student walks `6 km` North, turns Right and walks `8 km`. What is the shortest straight-line distance from the starting point?

1. Track `(x, y)` starting at `(0, 0)`: move `+6` North -> `(0, 6)`, then turn Right (East) and move `+8` -> `(8, 6)`.
2. Compute straight-line distance: `sqrt(8^2 + 6^2) = sqrt(64 + 36) = sqrt(100) = 10 km` in the **Northeast** direction.

## Common Trap to Avoid
- Adding total path traveled (`6 + 8 = 14 km`) when the question asks for **shortest displacement** (`10 km`), or applying Left/Right turns relative to paper North instead of current facing direction.
