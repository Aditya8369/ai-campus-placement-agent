# Gemini Contract Recordings & Offline Client Verification (#2002)

To keep unit and CI tests fast, deterministic, and faithful to the actual `google-genai` SDK wire format without calling the live Gemini API in CI, response fixtures are recorded under `tests/fixtures/gemini_recordings/`.

---

## 1. Recorded Response Shapes

All recordings are checked into `tests/fixtures/gemini_recordings/` with personal data, emails, phone numbers, and API credentials removed:

| Fixture | Scenario | Recorded Shape & Client Behavior |
|---|---|---|
| `success.json` | Valid JSON response | `candidates[0].finish_reason = "STOP"`, `candidates[0].content.parts[0].text`, `usage_metadata`, `prompt_feedback.block_reason = null`. Client parses JSON and normalizes `TokenUsage`. |
| `blocked.json` | Safety-blocked response | `prompt_feedback.block_reason = "SAFETY"`, `candidates = []`, `.text` raises `ValueError`. `GeminiProvider` raises non-retryable `AIBadRequestError`. |
| `rate_limited.json` | HTTP 429 quota/rate limit | `code = 429`, `status = "RESOURCE_EXHAUSTED"` Google API error payload. Maps to retryable `AIRateLimitError` and retries bounded attempts. |
| `truncated.json` | Mid-JSON output truncation | `candidates[0].finish_reason = "MAX_TOKENS"` with cut-off partial JSON string. Unrecoverable truncation raises `AIResponseFormatError`. |

---

## 2. Offline Client Verification & CI Enforcement

CI verifies both schema/PII hygiene and live-equivalent client replay with **zero network calls**:

```bash
python3 scripts/refresh_gemini_recordings.py --verify-only
python3 -m unittest -v tests/test_gemini_contract_recordings_2002.py
```

CI (`.github/workflows/ci.yml`) runs `python scripts/refresh_gemini_recordings.py --verify-only` in addition to the test suite, failing the build if:
- Any of `success`, `blocked`, `rate_limited`, or `truncated` is missing or deviates from the expected SDK structure.
- Any fixture contains unredacted emails, phone numbers, or API key patterns.
- Changes to `GeminiProvider`, `classify_provider_error`, or `utils/llm/service.py` break handling of any recorded scenario.

---

## 3. Refreshing Recordings Outside CI (Manual)

To refresh `success.json` and `truncated.json` against the live Gemini API outside CI using a real key:

```bash
export GEMINI_API_KEY="your-real-api-key"
python3 scripts/refresh_gemini_recordings.py --refresh
```

`record_live_gemini_responses()` automatically sanitizes all API keys, emails, and phone numbers via `sanitize_recording_payload()` and re-runs `verify_all_recorded_contracts()` before finishing. `--refresh` is blocked automatically when `CI=true`.
