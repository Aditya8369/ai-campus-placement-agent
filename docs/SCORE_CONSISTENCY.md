# Score Consistency & Deterministic Generation Settings (#2003)

Running the same resume and job description twice can produce inconsistent ATS or match scores if generation sampling parameters are left at non-deterministic defaults or if nucleus sampling (`top_p`) is left unconstrained.

This guide documents the explicit generation settings, the maximum acceptable score spread target, and how to measure repeat-run variance using `scripts/measure_score_spread.py`.

---

## 1. Explicit Generation Settings

All LLM requests constructed through `utils/gemini.py`, `utils/llm/service.py`, `utils/llm/gemini_provider.py`, `utils/llm/openai_provider.py`, and `utils/llm_provider.py` explicitly set both `temperature` and `top_p` from centralized configuration in `config.py`.

| Setting | Environment Variables | Default | Valid Range | Purpose |
|---|---|---|---|---|
| **Temperature** | `AI_TEMPERATURE`, `GEMINI_TEMPERATURE` | `0.0` | `[0.0, 2.0]` | Disables random token sampling during evaluation so repeated runs choose the highest-probability score tokens. |
| **Top-p (Nucleus Sampling)** | `AI_TOP_P`, `GEMINI_TOP_P` | `0.1` | `(0.0, 1.0]` | Restricts candidate token probability mass to the top nucleus, further stabilizing structured JSON scoring. |
| **Max Acceptable Spread** | `ANALYSIS_MAX_SCORE_SPREAD` | `3.0` | `[0.0, 100.0]` | Maximum tolerated `max - min` spread (out of 100 points) across repeated evaluations of identical inputs. |

Values outside valid bounds are automatically clamped in `config.py` and `utils/llm/service.py`.

---

## 2. Documented Acceptance Target

- **Live / Real LLM Mode**: Maximum score spread across repeated runs of the same resume and job description must be **`<= 3.0` points** (`ANALYSIS_MAX_SCORE_SPREAD=3`) for both `ats_score` and `match_percentage`.
- **Mock / CI Offline Mode**: Maximum score spread with deterministic generation settings (`temperature=0.0`, `top_p=0.1`) must be **`0.0` points** (`PASS`).

---

## 3. Running the Score Spread Measurement Script

Run `scripts/measure_score_spread.py` from the repository root (`ai-campus-placement-agent/`):

### Offline Mock Mode (Default / CI)
Uses `FakeLLMProvider` and the fictional sample resume (`tests/fixtures/smoke_sample_resume.txt`) with zero network calls:

```bash
python3 scripts/measure_score_spread.py --runs 5 --mode mock
```

### Live Model Mode (Opt-In)
Tests repeated consistency against the active configured provider (e.g., Gemini with `GEMINI_API_KEY` set):

```bash
python3 scripts/measure_score_spread.py --runs 5 --mode real
```

Optional overrides:
- `--temperature <float>` and `--top-p <float>` to test custom sampling parameters
- `--max-spread <float>` to override the pass/fail spread threshold
- `--json-out <path>` to save full per-run metrics as JSON

---

## 4. Recorded Benchmark Results

The following results were measured with `python3 scripts/measure_score_spread.py --runs 5 --mode mock` against `tests/fixtures/smoke_sample_resume.txt`:

| Configuration | Runs | `ats_score` (min–max, spread, stdev) | `match_percentage` (min–max, spread, stdev) | Max Spread | Target (`<= 3.0`) | Outcome |
|---|---|---|---|---|---|---|
| **Default Deterministic** (`temperature=0.0`, `top_p=0.1`) | 5 | `84.0–84.0`, spread `0.0`, stdev `0.00` | `80.0–80.0`, spread `0.0`, stdev `0.00` | `0.0` | `<= 3.0` | **PASS** |
| **Stochastic Baseline Comparison** (`temperature=0.7`, `top_p=0.95`) | 5 | `75.0–92.0`, spread `17.0`, stdev `5.95` | `71.0–88.0`, spread `17.0`, stdev `6.79` | `17.0` | `<= 3.0` | **FAIL** |
