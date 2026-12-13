# Property-Based Testing for Resume Text Handling

Property-based tests in [`tests/test_resume_text_properties.py`](../tests/test_resume_text_properties.py) generate randomized resume-like inputs containing odd whitespace (`\u00A0`, `\u200B`, `\uFEFF`, tabs, multi-newlines), Unicode ligatures and symbols, very long lines, and missing or mixed-case section headings.

## Checked Properties

1. **Idempotent Normalization:** `normalize_resume_text(normalize_resume_text(text)) == normalize_resume_text(text)`.
2. **Crash-Free Parsing & Section Preservation:** `parse_resume_sections(text)` never crashes on arbitrary inputs and preserves all non-heading body lines across the extracted sections.
3. **Bug Detection:** A regression test verifies that a deliberately broken non-idempotent normalizer is caught and prints its reproducible seed.

## Running Locally & in CI

CI runs the suite with a fixed seed (`20261212`) using Hypothesis (`hypothesis>=6.0.0`):

```bash
pytest tests/test_resume_text_properties.py --hypothesis-seed=20261212 -v
```

Without `hypothesis` installed, `unittest` runs the deterministic seeded generator:

```bash
PROPERTY_TEST_SEED=20261212 python -m unittest tests.test_resume_text_properties -v
```

## Reproducing a Failure

- **Hypothesis:** Copy the `--hypothesis-seed=<seed>` printed in the Hypothesis failure output and re-run:
  ```bash
  pytest tests/test_resume_text_properties.py --hypothesis-seed=<seed> -v
  ```
- **Seeded `unittest` runner:** Copy the `PROPERTY_TEST_SEED=<seed>` printed in the assertion message and re-run:
  ```bash
  PROPERTY_TEST_SEED=<seed> python -m unittest tests.test_resume_text_properties -v
  ```
