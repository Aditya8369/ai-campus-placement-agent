"""
Property-based tests for resume text validation, normalization, and section parsing (#2079).

Uses Hypothesis strategies when Hypothesis is installed (e.g. in CI with
`--hypothesis-seed=20261212`), and falls back to a deterministic seeded
generator (`PROPERTY_TEST_SEED`) under standard `unittest` so the suite runs
quickly in any environment and always prints a reproducible seed on failure.

Stated Invariants (#2079):
1. Validation and parsing never raise unexpected exceptions on arbitrary text
   (including very long lines, odd Unicode, control characters, and empty sections).
2. Output sections never contain text that was not present in the input text.
3. Empty and whitespace/zero-width-only inputs are rejected cleanly by validators
   and yield empty section maps from section parsers.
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

from utils.ats_score_service import extract_resume_sections  # noqa: E402
from utils.resume_section_parser import (  # noqa: E402
    CANONICAL_SECTION_ALIASES,
    ResumeParseValidationError,
    parse_resume_sections,
    validate_pasted_resume_text,
)
from utils.text_cleaner import normalize_resume_text  # noqa: E402

try:
    from hypothesis import given, settings, strategies as st

    HAS_HYPOTHESIS = True
except ImportError:
    HAS_HYPOTHESIS = False

DEFAULT_SEED = int(os.environ.get("PROPERTY_TEST_SEED", "20261212"))

_ODD_WHITESPACE = [" ", "  ", "\t", "\u00a0", "\u2003", "\u200b", "\ufeff", "\u200f", "\n", "\n\n\n"]
_UNICODE_TOKENS = [
    "ﬁnished",
    "ﬂow",
    "ﬀect",
    "résumé",
    "naïve",
    "C++",
    "C#",
    "Node.js",
    "• Built API",
    "➢ Optimized SQL",
    "▪ Python",
    "★ 40% faster",
    "エンジニア",
    "مصمم",
    "José García-López",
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
    include_headings = rng.random() > 0.3
    num_lines = rng.randint(1, 14)

    for _ in range(num_lines):
        if include_headings and rng.random() < 0.25:
            heading = rng.choice(_HEADINGS)
            if rng.random() < 0.5:
                heading = heading.title()
            lines.append(heading)
            continue

        word_count = rng.randint(3, 18) if rng.random() > 0.15 else rng.randint(40, 120)
        parts = []
        for _ in range(word_count):
            if rng.random() < 0.3:
                parts.append(rng.choice(_UNICODE_TOKENS))
            else:
                parts.append(
                    "".join(
                        rng.choices(
                            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
                            k=rng.randint(2, 10),
                        )
                    )
                )
            parts.append(rng.choice([" ", "  ", "\u00a0", "\t"]))
        line = "".join(parts)
        if rng.random() < 0.2:
            line = rng.choice(_ODD_WHITESPACE) + line + rng.choice(_ODD_WHITESPACE)
        lines.append(line)

    return rng.choice(["\n", "\r\n", "\n\n"]).join(lines)


def _generate_adversarial_text(rng: random.Random) -> str:
    """Generates arbitrary text: empty strings, whitespace-only, very long lines, odd Unicode, or empty headings."""
    mode = rng.choice(["empty_ws", "very_long_line", "empty_headings", "odd_unicode", "resume_like"])
    if mode == "empty_ws":
        return "".join(rng.choices(_ODD_WHITESPACE + ["\r", "\v"], k=rng.randint(0, 12)))
    if mode == "very_long_line":
        unit = rng.choice(["Python ", "#*_-", "expérience ", "\u00a0abc", "0123456789"])
        return unit * rng.randint(200, 1200)
    if mode == "empty_headings":
        picks = [rng.choice(_HEADINGS) for _ in range(rng.randint(2, 8))]
        return rng.choice(["\n", "\n\n"]).join(picks)
    if mode == "odd_unicode":
        chars = [
            chr(rng.randint(0x20, 0x2FFF))
            for _ in range(rng.randint(1, 200))
        ]
        # Avoid lone surrogates just like Hypothesis text strategy
        safe = "".join(c for c in chars if not (0xD800 <= ord(c) <= 0xDFFF))
        return safe
    return _generate_resume_like_text(rng)


def _run_seeded_property(
    prop_fn: Callable[[str], None],
    *,
    generator_fn: Callable[[random.Random], str] = _generate_resume_like_text,
    num_examples: int = 80,
    seed: int = DEFAULT_SEED,
) -> None:
    rng = random.Random(seed)
    for idx in range(num_examples):
        sample = generator_fn(rng)
        try:
            prop_fn(sample)
        except Exception as exc:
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

    _arbitrary_unicode_st = st.text(
        alphabet=st.characters(blacklist_categories=("Cs",)),
        min_size=0,
        max_size=2500,
    )
    _long_single_line_st = st.text(
        alphabet=st.characters(blacklist_categories=("Cs",), blacklist_characters="\r\n\u2028\u2029\x0b\x0c\x1c\x1d\x1e\x85"),
        min_size=500,
        max_size=6000,
    )
    _whitespace_only_st = st.text(
        alphabet=st.sampled_from([" ", "\t", "\n", "\r", "\u00a0", "\u2003", "\u200b", "\ufeff"]),
        min_size=0,
        max_size=40,
    )
    _adversarial_st = st.one_of(
        _arbitrary_unicode_st,
        _long_single_line_st,
        _whitespace_only_st,
        _resume_text_st,
    )


def _assert_normalization_idempotent(text: str) -> None:
    once = normalize_resume_text(text)
    twice = normalize_resume_text(once)
    assert isinstance(once, str)
    assert twice == once, f"normalize_resume_text is not idempotent: len({len(once)}) != len({len(twice)})"


def _assert_section_splitting_no_crash_and_preserves_body(text: str) -> None:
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


def _assert_parsers_never_crash_and_output_comes_only_from_input(text: str) -> None:
    """
    Invariant (#2079):
    1. Validation and section parsers never raise unexpected exceptions on arbitrary text.
    2. Output sections never contain text that does not appear in the input.
    """
    # 1. validate_pasted_resume_text only returns str or raises ResumeParseValidationError
    try:
        validated = validate_pasted_resume_text(text)
        assert isinstance(validated, str)
        assert len(validated) >= 100
    except ResumeParseValidationError as val_err:
        assert isinstance(val_err.message, str) and len(val_err.message) > 0

    # 2. parse_resume_sections invariant: every non-empty output line came from input
    parsed = parse_resume_sections(text)
    assert isinstance(parsed, dict)
    assert isinstance(parsed.get("sections"), dict)
    for sec_name, sec_body in parsed["sections"].items():
        assert isinstance(sec_body, str), f"Section {sec_name} is not a str"
        for out_line in sec_body.split("\n"):
            if out_line:
                assert out_line in text, (
                    f"Output section '{sec_name}' contains text not found in input: {out_line!r}"
                )

    # 3. extract_resume_sections invariant: every non-empty output line came from input
    ats_sections = extract_resume_sections(text)
    assert isinstance(ats_sections, dict)
    for sec_name, sec_body in ats_sections.items():
        assert isinstance(sec_body, str), f"ATS section {sec_name} is not a str"
        for out_line in sec_body.split("\n"):
            if out_line:
                assert out_line in text, (
                    f"ATS section '{sec_name}' contains text not found in input: {out_line!r}"
                )


def _assert_empty_input_rejected_cleanly(ws_text: str) -> None:
    """
    Invariant (#2079):
    Empty or whitespace/invisible-character-only inputs are rejected with
    ResumeParseValidationError and produce only empty section strings.
    """
    try:
        validate_pasted_resume_text(ws_text)
        raise AssertionError(f"Empty/whitespace input {ws_text!r} should have been rejected")
    except ResumeParseValidationError:
        pass

    parsed = parse_resume_sections(ws_text)
    assert parsed["detected_sections"] == []

    # Strip-only whitespace input yields completely blank sections
    if not ws_text.strip():
        assert all(v == "" for v in parsed["sections"].values())
        assert all(v == "" for v in extract_resume_sections(ws_text).values())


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

    def test_validation_and_parsing_invariants_on_arbitrary_text(self):
        if HAS_HYPOTHESIS:
            @settings(max_examples=80, deadline=1000)
            @given(_adversarial_st)
            def _check(text: str) -> None:
                _assert_parsers_never_crash_and_output_comes_only_from_input(text)

            _check()
        else:
            _run_seeded_property(
                _assert_parsers_never_crash_and_output_comes_only_from_input,
                generator_fn=_generate_adversarial_text,
                num_examples=100,
            )

    def test_empty_and_whitespace_inputs_are_rejected_cleanly(self):
        if HAS_HYPOTHESIS:
            @settings(max_examples=50, deadline=500)
            @given(_whitespace_only_st)
            def _check(ws_text: str) -> None:
                _assert_empty_input_rejected_cleanly(ws_text)

            _check()
        else:
            _run_seeded_property(
                _assert_empty_input_rejected_cleanly,
                generator_fn=lambda rng: "".join(rng.choices(_ODD_WHITESPACE, k=rng.randint(0, 12))),
                num_examples=60,
            )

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
