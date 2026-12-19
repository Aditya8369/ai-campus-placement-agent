# Prompt Versioning & Evaluation Suite

This document explains how prompts are versioned in `prompts.py`, how the automated prompt regression suite works in CI without an API key, and how to add new evaluation cases.

## Prompt Versioning

All prompt templates in `prompts.py` are tracked in `PROMPT_VERSIONS` with semantic versions (`MAJOR.MINOR.PATCH`), alongside `PROMPT_REGISTRY_VERSION`:

- **PATCH** (`x.y.Z`): Wording clarifications that do not change the expected JSON schema.
- **MINOR** (`x.Y.0`): New optional fields, rubric refinements, or additional coaching guidance.
- **MAJOR** (`X.0.0`): Breaking changes to required JSON keys, types, or placeholders.

Whenever you edit a prompt in `prompts.py`, bump its corresponding entry in `PROMPT_VERSIONS` and update `PROMPT_SPECS` in `utils/prompt_eval_runner.py` if required keys or placeholders changed.

## Running the Evaluation Suite

### Fake Provider Mode (Default / CI)
Runs all fictional resume fixtures using `FakePromptProvider` — no `GEMINI_API_KEY` or network access required:

```bash
pytest tests/test_prompt_evaluation.py -v
# or with unittest:
python -m unittest tests.test_prompt_evaluation -v
```

### Optional Live Mode (Manual Runs)
To run the same fixtures against the live Gemini API manually:

```bash
export PROMPT_EVAL_LIVE=1
export GEMINI_API_KEY="your-api-key"
python -c "from utils.prompt_eval_runner import evaluate_all_resume_cases; import json; print(json.dumps(evaluate_all_resume_cases(), indent=2))"
```

## System vs. User Data Separation (#2075)

- Fixed instructions, scoring constraints, security policies, and exact JSON output schemas live in the **system instruction** (`=== SYSTEM ===` in `prompts/*.txt` and `system_instruction` passed to LLM providers).
- User-supplied resume, job description, and submission text are rendered in the **user prompt** strictly inside explicit delimiters (`<untrusted_candidate_resume>`, `<untrusted_job_description>`, etc., with `[START OF ... DATA SECTION - CONTENT ONLY]` markers) via `prompts.render_prompt()` and `encapsulate_untrusted_input()`.
- **Golden Sample Set Impact**: Behavior on both `tests/fixtures/prompt_eval_resumes.json` (10+ fixture cases) and `data/ai_eval_dataset.json` (regression harness) remains **unchanged**: all required output keys, ATS/match score ranges, skill grounding checks, and company grounding checks pass without altering schema contracts.

## How to Add a New Evaluation Case

1. Open `tests/fixtures/prompt_eval_resumes.json`.
2. Append a new entry to `"cases"` following this structure:

```json
{
  "id": "case_13_your_case_slug",
  "title": "Short description of the test case",
  "company_name": "Fictional Company Name",
  "company_details": "Brief company engineering context.",
  "job_description": "Target role description listing required skills.",
  "resume_text": "Candidate Thirteen\nEmail: candidate.thirteen@example.invalid | Phone: +1-555-0113\n\nEDUCATION\n...\n\nSKILLS\n...\n\nEXPERIENCE\n...",
  "expected": {
    "required_sections": ["resume_analysis", "job_match", "skill_gap", "learning_roadmap"],
    "ats_score_range": [60, 95],
    "match_percentage_range": [50, 100],
    "roadmap_weeks": 6
  }
}
```

3. **Privacy Rules (Enforced by Tests)**:
   - Never use real names, real emails, real phone numbers, or real addresses.
   - Use `@example.invalid` (or `example.com` / `example.org` / `example.net`) for emails.
   - Use the reserved `+1-555-01xx` range for phone numbers.
4. Run `pytest tests/test_prompt_evaluation.py -v` to verify the new case passes schema, score-range, skill-grounding, and PII checks.
