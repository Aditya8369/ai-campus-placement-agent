"""
Property-based tests for resume text normalization and section splitting.

Uses Hypothesis strategies when Hypothesis is installed (e.g. in CI with
`--hypothesis-seed=20261212`), and falls back to a deterministic seeded
generator (`PROPERTY_TEST_SEED`) under standard `unittest` so the suite runs
quickly in any environment and always prints a reproducible seed on failure.
"""

import os
import random
import re
import sys
import types
import unittest
from typing import Callable, List

if "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

from utils.resume_section_parser import CANONICAL_SECTION_ALIASES, parse_resume_sections
from utils.text_cleaner import normalize_resume_text

try:
    from hypothesis import given, settings, strategies as st

    HAS_HYPOTHESIS = True
except ImportError:
    HAS_HYPOTHESIS = False

DEFAULT_SEED = int(os.environ.get("PROPERTY_TEST_SEED", "20261212"))

_ODD_WHITESPACE = [" ", "  ", "\t", "\u00a0", "\u2003", "\u200b", "\ufeff", "\n", "\n\n\n"]
_UNICODE_TOKENS = [
    "ﬁnished", "ﬂow", "ﬀect", "résumé", "naïve", "C++", "C#", "Node.js",
    "• Built API", "➢ Optimized SQL", "▪ Python", "★ 40% faster",
]
_HEADINGS = ["SUMMARY", "SKILLS", "EXPERIENCE", "PROJECTS", "EDUCATION"]
_ALL_ALIAS_SET = {
    alias.lower()
    for aliases in CANONICAL_SECTION_ALIASES.values()
    for alias in aliases
}


def _generate_resume_like_text(rng: random.Random) -> str:
    """Deterministic generator for resume-like text with odd whitespace, unicode, long lines, and optional headings."""
    lines: List[str] = []
    # Optionally omit all headings (about 30% of samples)
    include_headings = rng.random() > 0.3
    num_lines = rng.randint(1, 14)

    for _ in range(num_lines):
        if include_headings and rng.random() < 0.25:
            heading = rng.choice(_HEADINGS)
            if rng.random() < 0.5:
                heading = heading.title()
            lines.append(heading)
            continue

        # Mix normal words, unicode/ligatures, odd whitespace, and occasional very long lines
        word_count = rng.randint(3, 18) if rng.random() > 0.15 else rng.randint(40, 120)
        parts = []
        for _ in range(word_count):
            if rng.random() < 0.3:
                parts.append(rng.choice(_UNICODE_TOKENS))
            else:
                parts.append(
                    "".join(rng.choices("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", k=rng.randint(2, 10)))
                )
            parts.append(rng.choice([" ", "  ", "\u00a0", "\t"]))
        line = "".join(parts)
        if rng.random() < 0.2:
            line = rng.choice(_ODD_WHITESPACE) + line + rng.choice(_ODD_WHITESPACE)
        lines.append(line)

    return rng.choice(["\n", "\r\n", "\n\n"]).join(lines)


def _run_seeded_property(
    prop_fn: Callable[[str], None],
    *,
    num_examples: int = 80,
    seed: int = DEFAULT_SEED,
) -> None:
    rng = random.Random(seed)
    for idx in range(num_examples):
        sample = _generate_resume_like_text(rng)
        try:
            prop_fn(sample)
        except AssertionError as exc:
            raise AssertionError(
                f"Property failed on example #{idx} (reproduce with PROPERTY_TEST_SEED={seed}): {exc}"
            ) from exc


if HAS_HYPOTHESIS:
    _odd_ws_st = st.sampled_from(_ODD_WHITESPACE)
    _token_st = st.one_of(
        st.text(
            alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-./#",
            min_size=1,
            max_size=14,
        ),
        st.sampled_from(_UNICODE_TOKENS),
    )
    _line_st = st.lists(_token_st, min_size=1, max_size=30).map(lambda ws: " ".join(ws))
    _long_line_st = st.lists(_token_st, min_size=40, max_size=100).map(lambda ws: " ".join(ws))
    _heading_st = st.sampled_from(_HEADINGS + [h.title() for h in _HEADINGS])
    _resume_text_st = st.lists(
        st.one_of(_line_st, _long_line_st, _heading_st, _odd_ws_st),
        min_size=1,
        max_size=18,
    ).map(lambda parts: "\n".join(parts))


def _assert_normalization_idempotent(text: str) -> None:
    once = normalize_resume_text(text)
    twice = normalize_resume_text(once)
    assert isinstance(once, str)
    assert twice == once, f"normalize_resume_text is not idempotent: len({len(once)}) != len({len(twice)})"


def _assert_section_splitting_no_crash_and_preserves_body(text: str) -> None:
    # Avoid LinkedIn footer/sidebar special lines so body-preservation invariant is exact
    safe_lines = [
        ln for ln in text.splitlines()
        if not re.match(r"^\s*Page\s+\d+\s+of\s+\d+\s*$", ln, re.IGNORECASE)
    ]
    clean_input = "\n".join(safe_lines)
    parsed = parse_resume_sections(clean_input)
    assert isinstance(parsed, dict)
    assert "sections" in parsed and isinstance(parsed["sections"], dict)

    combined_output = "\n".join(parsed["sections"].values())
    for line in safe_lines:
        stripped = line.strip()
        if not stripped:
            continue
        norm_heading = re.sub(r"[:\-\s]+$", "", stripped).strip().lower()
        if norm_heading in _ALL_ALIAS_SET:
            continue
        assert stripped in combined_output, f"Lost line during section splitting: {stripped!r}"


class TestResumeTextProperties(unittest.TestCase):
    def test_normalization_is_idempotent(self):
        if HAS_HYPOTHESIS:
            @settings(max_examples=80, deadline=None)
            @given(_resume_text_st)
            def _check(text: str) -> None:
                _assert_normalization_idempotent(text)

            _check()
        else:
            _run_seeded_property(_assert_normalization_idempotent, num_examples=80)

    def test_section_splitting_never_crashes_and_loses_no_text(self):
        if HAS_HYPOTHESIS:
            @settings(max_examples=80, deadline=None)
            @given(_resume_text_st)
            def _check(text: str) -> None:
                _assert_section_splitting_no_crash_and_preserves_body(text)

            _check()
        else:
            _run_seeded_property(_assert_section_splitting_no_crash_and_preserves_body, num_examples=80)

    def test_deliberate_normalization_bug_is_caught_with_reproducible_seed(self):
        def buggy_normalize(raw: str) -> str:
            # Deliberately non-idempotent bug: strips another trailing char every call
            s = normalize_resume_text(raw)
            return s[:-1] if len(s) > 1 else s

        def _buggy_prop(text: str) -> None:
            once = buggy_normalize(text)
            twice = buggy_normalize(once)
            assert twice == once, "Buggy normalizer is not idempotent"

        with self.assertRaises(AssertionError) as ctx:
            _run_seeded_property(_buggy_prop, num_examples=20, seed=20261212)
        self.assertIn("PROPERTY_TEST_SEED=20261212", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
