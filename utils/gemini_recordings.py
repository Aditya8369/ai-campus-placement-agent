"""
Sanitized Gemini API Contract Recordings, Replay Client & Live Refresh Helper (#2002).

Provides:
- Contract validation for recorded Gemini response fixtures (`success`, `blocked`,
  `rate_limited`, `truncated`) with strict PII and credential hygiene checks.
- Offline SDK-shaped replay objects and `RecordedGeminiClient` so `GeminiProvider`,
  `utils.llm.service`, and `utils.gemini` can be tested against real wire shapes
  without network access.
- Safe sanitization and opt-in live refresh logic (`record_live_gemini_responses`)
  intended strictly for manual execution outside CI with a real `GEMINI_API_KEY`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

from utils.llm.errors import (
    AIBadRequestError,
    AIRateLimitError,
    AIResponseFormatError,
    scrub_api_key,
)
from utils.llm.gemini_provider import GeminiProvider
from utils.llm.service import use_provider

RECORDINGS_DIR = (
    Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "gemini_recordings"
)

REQUIRED_RECORDING_SCENARIOS: Tuple[str, ...] = (
    "success",
    "blocked",
    "rate_limited",
    "truncated",
)

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4})(?!\d)"
)
SECRET_PATTERNS = (
    re.compile(r"\bAIza[0-9A-Za-z\-_]{25,}\b"),
    re.compile(r"\bsk-(?:proj-)?[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"(?i)x-goog-api-key\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{12,}"),
)


def sanitize_recording_payload(value: Any) -> Any:
    """
    Recursively remove credentials, API keys, emails, and phone numbers from
    recorded Gemini response data before persisting to disk.
    """
    if isinstance(value, dict):
        return {k: sanitize_recording_payload(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_recording_payload(item) for item in value]
    if isinstance(value, str):
        cleaned = scrub_api_key(value)
        cleaned = EMAIL_PATTERN.sub("[EMAIL]", cleaned)
        cleaned = PHONE_PATTERN.sub("[PHONE]", cleaned)
        return cleaned
    return value


def find_pii_or_secrets(value: Any, path: str = "$") -> List[str]:
    """Return a list of paths containing unredacted emails, phone numbers, or secrets."""
    issues: List[str] = []
    if isinstance(value, dict):
        for k, v in value.items():
            issues.extend(find_pii_or_secrets(v, f"{path}.{k}"))
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            issues.extend(find_pii_or_secrets(item, f"{path}[{idx}]"))
    elif isinstance(value, str):
        if EMAIL_PATTERN.search(value):
            issues.append(f"Unredacted email at {path}")
        if PHONE_PATTERN.search(value):
            issues.append(f"Unredacted phone number at {path}")
        for pat in SECRET_PATTERNS:
            if pat.search(value):
                issues.append(f"Unredacted API secret pattern at {path}")
    return issues


def load_recording(
    scenario: str, recordings_dir: Optional[Path | str] = None
) -> Dict[str, Any]:
    """Load a recorded Gemini contract JSON fixture by scenario name."""
    base_dir = Path(recordings_dir) if recordings_dir else RECORDINGS_DIR
    file_path = base_dir / f"{scenario}.json"
    if not file_path.exists():
        raise FileNotFoundError(f"Missing Gemini contract recording: {file_path}")
    with file_path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    if not isinstance(payload, dict):
        raise ValueError(f"Recording {file_path} must contain a JSON object.")
    return payload


def validate_recording_contract(
    payload: Dict[str, Any], expected_scenario: Optional[str] = None
) -> List[str]:
    """
    Validate structural contract and zero-PII guarantees for a recorded Gemini scenario.
    Returns a list of human-readable error strings (empty list means valid).
    """
    errors: List[str] = []
    if not isinstance(payload, dict):
        return ["Recording must be a JSON object."]

    scenario = payload.get("scenario")
    if expected_scenario and scenario != expected_scenario:
        errors.append(
            f"Expected scenario {expected_scenario!r}, found {scenario!r}."
        )
    elif scenario not in REQUIRED_RECORDING_SCENARIOS:
        errors.append(f"Unknown scenario {scenario!r}.")

    if not payload.get("schema_version"):
        errors.append("Missing 'schema_version'.")
    if payload.get("sdk") != "google-genai":
        errors.append("Expected 'sdk' to be 'google-genai'.")

    pii_issues = find_pii_or_secrets(payload)
    errors.extend(pii_issues)

    if scenario == "rate_limited":
        err = payload.get("error")
        if not isinstance(err, dict):
            errors.append("rate_limited recording must include an 'error' object.")
        else:
            if err.get("code") != 429:
                errors.append(f"rate_limited error.code must be 429, got {err.get('code')!r}.")
            status = str(err.get("status") or "").upper()
            if status != "RESOURCE_EXHAUSTED":
                errors.append(
                    f"rate_limited error.status must be 'RESOURCE_EXHAUSTED', got {status!r}."
                )
        return errors

    resp = payload.get("response")
    if not isinstance(resp, dict):
        errors.append(f"{scenario} recording must include a 'response' object.")
        return errors

    if "prompt_feedback" not in resp or "usage_metadata" not in resp:
        errors.append(f"{scenario} response must contain 'prompt_feedback' and 'usage_metadata'.")

    candidates = resp.get("candidates")
    if not isinstance(candidates, list):
        errors.append(f"{scenario} response.candidates must be a list.")
        return errors

    if scenario == "success":
        if not candidates:
            errors.append("success recording must have at least one candidate.")
        else:
            c0 = candidates[0]
            if c0.get("finish_reason") != "STOP":
                errors.append(
                    f"success candidate finish_reason must be 'STOP', got {c0.get('finish_reason')!r}."
                )
            parts = ((c0.get("content") or {}).get("parts") or [])
            if not parts or not isinstance(parts[0].get("text"), str) or not parts[0]["text"].strip():
                errors.append("success candidate must contain non-empty parts[0].text.")

    elif scenario == "blocked":
        pf = resp.get("prompt_feedback") or {}
        block_reason = pf.get("block_reason")
        c0_finish = candidates[0].get("finish_reason") if candidates else None
        if not block_reason and c0_finish not in ("SAFETY", "RECITATION", "PROHIBITED_CONTENT", "SPII", "BLOCKLIST"):
            errors.append(
                "blocked recording must specify prompt_feedback.block_reason or candidate finish_reason block."
            )

    elif scenario == "truncated":
        if not candidates:
            errors.append("truncated recording must include a candidate.")
        else:
            c0 = candidates[0]
            if c0.get("finish_reason") != "MAX_TOKENS":
                errors.append(
                    f"truncated candidate finish_reason must be 'MAX_TOKENS', got {c0.get('finish_reason')!r}."
                )
            parts = ((c0.get("content") or {}).get("parts") or [])
            if not parts or not isinstance(parts[0].get("text"), str) or not parts[0]["text"].strip():
                errors.append("truncated candidate must contain partial text output.")

    return errors


class _RecordedSDKResponse:
    """Mimics `google.genai.types.GenerateContentResponse` from recorded JSON."""

    def __init__(self, resp_dict: Dict[str, Any]):
        self.model_version = resp_dict.get("model_version", "gemini-2.5-flash")
        self.response_id = resp_dict.get("response_id", "")
        self._text_access_raises = resp_dict.get("text_access_raises")

        pf = resp_dict.get("prompt_feedback") or {}
        self.prompt_feedback = SimpleNamespace(
            block_reason=pf.get("block_reason"),
            safety_ratings=[SimpleNamespace(**sr) for sr in (pf.get("safety_ratings") or [])],
        )

        um = resp_dict.get("usage_metadata") or {}
        self.usage_metadata = SimpleNamespace(
            prompt_token_count=um.get("prompt_token_count", 0),
            candidates_token_count=um.get("candidates_token_count", 0),
            total_token_count=um.get("total_token_count", 0),
        )

        built_candidates = []
        for cand in resp_dict.get("candidates") or []:
            content_raw = cand.get("content") or {}
            parts = [SimpleNamespace(**p) for p in (content_raw.get("parts") or [])]
            built_candidates.append(
                SimpleNamespace(
                    index=cand.get("index", 0),
                    finish_reason=cand.get("finish_reason"),
                    safety_ratings=[
                        SimpleNamespace(**sr) for sr in (cand.get("safety_ratings") or [])
                    ],
                    content=SimpleNamespace(
                        role=content_raw.get("role", "model"),
                        parts=parts,
                    ),
                )
            )
        self.candidates = built_candidates

    @property
    def text(self) -> Optional[str]:
        if self._text_access_raises:
            raise ValueError(self._text_access_raises)
        if not self.candidates:
            return None
        parts = getattr(getattr(self.candidates[0], "content", None), "parts", None) or []
        texts = [getattr(p, "text", "") for p in parts if getattr(p, "text", None)]
        return "".join(texts) if texts else None


class RecordedGeminiAPIError(Exception):
    """Mimics `google.genai.errors.APIError` with code, status, and JSON error payload."""

    def __init__(self, err_dict: Dict[str, Any]):
        self.code = err_dict.get("code", 429)
        self.status = err_dict.get("status", "RESOURCE_EXHAUSTED")
        self.details = err_dict.get("payload") or {}
        raw = err_dict.get("raw_string") or err_dict.get("message") or f"{self.code} {self.status}"
        super().__init__(raw)


class RecordedGeminiModels:
    def __init__(self, recording: Dict[str, Any]):
        self._recording = recording
        self.calls: List[Dict[str, Any]] = []

    def generate_content(self, model=None, contents=None, config=None):
        self.calls.append({"model": model, "contents": contents, "config": config})
        if "error" in self._recording and self._recording.get("error"):
            raise RecordedGeminiAPIError(self._recording["error"])
        return _RecordedSDKResponse(self._recording["response"])


class RecordedGeminiClient:
    """Drop-in mock client backed by a recorded Gemini contract fixture."""

    def __init__(self, recording: Dict[str, Any]):
        self.models = RecordedGeminiModels(recording)


def verify_all_recorded_contracts(
    recordings_dir: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """
    Validate all 4 required recordings and exercise the actual `GeminiProvider` +
    `utils.llm.service` client layer offline against each recording.
    Raises RuntimeError on any contract mismatch.
    """
    from utils.gemini import generate_json_response

    summary: Dict[str, Any] = {"scenarios": {}, "passed": True}

    for scenario in REQUIRED_RECORDING_SCENARIOS:
        rec = load_recording(scenario, recordings_dir=recordings_dir)
        errors = validate_recording_contract(rec, expected_scenario=scenario)
        if errors:
            raise RuntimeError(f"Contract validation failed for {scenario}: {'; '.join(errors)}")

        sdk_client = RecordedGeminiClient(rec)
        provider = GeminiProvider(client_factory=lambda timeout=None, c=sdk_client: c)

        with use_provider(provider):
            if scenario == "success":
                out = generate_json_response(
                    "Return structured analysis JSON",
                    "Candidate resume text",
                    max_retries=0,
                )
                if not isinstance(out, dict) or "resume_analysis" not in out:
                    raise RuntimeError("Contract replay for 'success' did not return expected JSON dict.")
            elif scenario == "blocked":
                try:
                    generate_json_response("Return JSON", "Prompt", max_retries=0)
                    raise RuntimeError("Expected AIBadRequestError for 'blocked' recording.")
                except AIBadRequestError:
                    pass
            elif scenario == "rate_limited":
                try:
                    generate_json_response(
                        "Return JSON",
                        "Prompt",
                        max_attempts=2,
                        initial_delay=0.0,
                        _sleep_fn=lambda _: None,
                    )
                    raise RuntimeError("Expected AIRateLimitError for 'rate_limited' recording.")
                except AIRateLimitError:
                    pass
            elif scenario == "truncated":
                try:
                    generate_json_response("Return JSON", "Prompt", max_retries=0)
                    raise RuntimeError("Expected AIResponseFormatError for 'truncated' recording.")
                except AIResponseFormatError:
                    pass

        summary["scenarios"][scenario] = {
            "valid": True,
            "calls": len(sdk_client.models.calls),
        }

    return summary


def serialize_sdk_response(response: Any) -> Dict[str, Any]:
    """Serialize a live `google.genai` GenerateContentResponse into our contract format."""
    pf = getattr(response, "prompt_feedback", None)
    um = getattr(response, "usage_metadata", None)
    raw_candidates = getattr(response, "candidates", None) or []

    candidates_out = []
    for cand in raw_candidates:
        content = getattr(cand, "content", None)
        parts_out = [
            {"text": getattr(p, "text", "") or ""}
            for p in (getattr(content, "parts", None) or [])
        ]
        safety_out = [
            {
                "category": str(getattr(sr, "category", "")),
                "probability": str(getattr(sr, "probability", "")),
                "blocked": bool(getattr(sr, "blocked", False)),
            }
            for sr in (getattr(cand, "safety_ratings", None) or [])
        ]
        candidates_out.append(
            {
                "index": int(getattr(cand, "index", 0) or 0),
                "finish_reason": GeminiProvider._normalize_reason(
                    getattr(cand, "finish_reason", None)
                ),
                "safety_ratings": safety_out,
                "content": {
                    "role": getattr(content, "role", "model") or "model",
                    "parts": parts_out,
                },
            }
        )

    return {
        "model_version": getattr(response, "model_version", "gemini-2.5-flash"),
        "response_id": getattr(response, "response_id", ""),
        "prompt_feedback": {
            "block_reason": (
                GeminiProvider._normalize_reason(getattr(pf, "block_reason", None)) or None
            ),
            "safety_ratings": [
                {
                    "category": str(getattr(sr, "category", "")),
                    "probability": str(getattr(sr, "probability", "")),
                    "blocked": bool(getattr(sr, "blocked", False)),
                }
                for sr in (getattr(pf, "safety_ratings", None) or [])
            ],
        },
        "candidates": candidates_out,
        "usage_metadata": {
            "prompt_token_count": int(getattr(um, "prompt_token_count", 0) or 0),
            "candidates_token_count": int(getattr(um, "candidates_token_count", 0) or 0),
            "total_token_count": int(getattr(um, "total_token_count", 0) or 0),
        },
    }


def record_live_gemini_responses(
    api_key: str,
    *,
    model: str = "gemini-2.5-flash",
    recordings_dir: Optional[Path | str] = None,
) -> Dict[str, Path]:
    """
    Refresh `success` and `truncated` contract recordings against the live Gemini API
    using a real API key outside CI, stripping all personal data and secrets before saving.
    """
    from google import genai
    from google.genai import types

    if not api_key or not api_key.strip():
        raise ValueError("A non-empty GEMINI_API_KEY is required to refresh live recordings.")

    target_dir = Path(recordings_dir) if recordings_dir else RECORDINGS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    client = genai.Client(api_key=api_key.strip())
    written: Dict[str, Path] = {}

    sample_prompt = (
        "Analyze this fictional resume (Python, Flask, PostgreSQL, Docker) and return JSON "
        "with resume_analysis.ats_score, resume_analysis.summary, job_match.match_percentage."
    )

    success_resp = client.models.generate_content(
        model=model,
        contents=sample_prompt,
        config=types.GenerateContentConfig(
            system_instruction="Return compact JSON.",
            response_mime_type="application/json",
            temperature=0.0,
            top_p=0.1,
        ),
    )
    success_doc = sanitize_recording_payload(
        {
            "schema_version": "1.0",
            "scenario": "success",
            "description": "Recorded sanitized google-genai GenerateContentResponse shape for a successful structured resume analysis.",
            "sdk": "google-genai",
            "model": model,
            "response": serialize_sdk_response(success_resp),
        }
    )
    success_path = target_dir / "success.json"
    success_path.write_text(json.dumps(success_doc, indent=2) + "\n", encoding="utf-8")
    written["success"] = success_path

    trunc_resp = client.models.generate_content(
        model=model,
        contents=sample_prompt,
        config=types.GenerateContentConfig(
            system_instruction="Return verbose multi-paragraph JSON.",
            response_mime_type="application/json",
            temperature=0.0,
            top_p=0.1,
            max_output_tokens=20,
        ),
    )
    trunc_doc = sanitize_recording_payload(
        {
            "schema_version": "1.0",
            "scenario": "truncated",
            "description": "Recorded sanitized google-genai GenerateContentResponse shape when generation stops early with finish_reason MAX_TOKENS.",
            "sdk": "google-genai",
            "model": model,
            "response": serialize_sdk_response(trunc_resp),
        }
    )
    trunc_path = target_dir / "truncated.json"
    trunc_path.write_text(json.dumps(trunc_doc, indent=2) + "\n", encoding="utf-8")
    written["truncated"] = trunc_path

    return written
