---
slug: coding-and-decoding
topic: Coding and Decoding
category: logical_reasoning
category_label: Logical Reasoning
title: Coding and Decoding — Formula Sheet & Shortcuts
---

## Core Formulas & Shortcuts
- **EJOTY Anchor Positions:** `E=5`, `J=10`, `O=15`, `T=20`, `Y=25` for instant `A=1..Z=26` indexing
- **Opposite Letter Pairs (Sum = 27):** `Opposite(pos) = 27 - pos` (`A<->Z`, `B<->Y`, `C<->X`, ..., `M<->N`)
- **Common Cipher Families:** Fixed Caesar shift (`+k`), alternating shifts (`+1, -2, +3`), reversed-word + shift, vowel/consonant split shifts
- **Number-Word Coding:** Check sum of letter positions, count of letters/vowels, or reverse-alphabet values (`27 - pos`)

## Worked Example
In a certain code, `CAMPUS` is written as `DBNQVT`. How is `PLACE` written in that code?

1. Compare letter positions: `C(+1)->D`, `A(+1)->B`, `M(+1)->N`, `P(+1)->Q`, `U(+1)->V`, `S(+1)->T`.
2. Rule: Uniform `+1` forward shift per letter.
3. Apply `+1` to `PLACE`: `P->Q`, `L->M`, `A->B`, `C->D`, `E->F` -> `QMBDF`.

## Common Trap to Avoid
- Checking only the first two letters and missing patterns where the word is reversed before shifting or where vowels use a different offset from consonants.
