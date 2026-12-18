import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from utils.gemini import (
    AIBadRequestError,
    AIRateLimitError,
    AIResponseFormatError,
    generate_json_response,
    generate_text_response,
)
from utils.gemini_recordings import (
    RECORDINGS_DIR,
    REQUIRED_RECORDING_SCENARIOS,
    RecordedGeminiClient,
    find_pii_or_secrets,
    load_recording,
    sanitize_recording_payload,
    validate_recording_contract,
    verify_all_recorded_contracts,
)
from utils.llm.gemini_provider import GeminiProvider
from utils.llm.service import use_provider


REPO_ROOT = Path(__file__).resolve().parent.parent


class GeminiContractRecordings2002Tests(unittest.TestCase):
    def test_all_required_recordings_exist_and_contain_zero_pii_or_secrets(self):
        for scenario in REQUIRED_RECORDING_SCENARIOS:
            with self.subTest(scenario=scenario):
                rec = load_recording(scenario)
                errors = validate_recording_contract(rec, expected_scenario=scenario)
                self.assertEqual(errors, [], f"Contract errors for {scenario}: {errors}")
                self.assertEqual(find_pii_or_secrets(rec), [])

    def test_sanitize_recording_payload_strips_emails_phones_and_api_keys(self):
        dirty = {
            "text": "Contact jane.doe@corp.com or +1-415-555-0199 key=AIzaSyDummyKeyForTest1234567890abcd",
            "nested": ["Bearer sk-test1234567890abcdefghij"],
        }
        cleaned = sanitize_recording_payload(dirty)
        self.assertEqual(find_pii_or_secrets(cleaned), [])
        self.assertIn("[EMAIL]", cleaned["text"])
        self.assertIn("[PHONE]", cleaned["text"])
        self.assertIn("[REDACTED_SECRET]", cleaned["text"])
        self.assertIn("[REDACTED_SECRET]", cleaned["nested"][0])

    def test_client_replay_success_extracts_json_and_token_usage_without_network(self):
        rec = load_recording("success")
        sdk_client = RecordedGeminiClient(rec)
        provider = GeminiProvider(client_factory=lambda timeout=None: sdk_client)

        with use_provider(provider):
            parsed = generate_json_response(
                "Return JSON",
                "Evaluate backend candidate",
                max_retries=0,
            )
        self.assertEqual(parsed["resume_analysis"]["ats_score"], 86)
        self.assertEqual(parsed["job_match"]["match_percentage"], 82)
        self.assertEqual(len(sdk_client.models.calls), 1)

        with use_provider(provider):
            text_resp = generate_text_response("Return text", "Evaluate backend", max_retries=0)
        self.assertEqual(text_resp.usage.prompt_tokens, 312)
        self.assertEqual(text_resp.usage.completion_tokens, 94)
        self.assertEqual(text_resp.usage.total_tokens, 406)

    def test_client_replay_blocked_raises_non_retryable_bad_request(self):
        rec = load_recording("blocked")
        sdk_client = RecordedGeminiClient(rec)
        provider = GeminiProvider(client_factory=lambda timeout=None: sdk_client)

        with use_provider(provider):
            with self.assertRaises(AIBadRequestError) as ctx:
                generate_json_response("Return JSON", "Prompt", max_retries=2, _sleep_fn=lambda _: None)

        self.assertFalse(ctx.exception.retryable)
        self.assertEqual(len(sdk_client.models.calls), 1)

        # Also verify candidate-level finish_reason == SAFETY without prompt_feedback block
        cand_blocked_resp = SimpleNamespace(
            prompt_feedback=SimpleNamespace(block_reason=None, safety_ratings=[]),
            candidates=[SimpleNamespace(finish_reason="SAFETY", content=None)],
            usage_metadata=None,
            text=None,
        )
        with self.assertRaises(AIBadRequestError):
            GeminiProvider._extract_response_text(cand_blocked_resp)

    def test_client_replay_rate_limited_retries_and_maps_to_rate_limit_error(self):
        rec = load_recording("rate_limited")
        sdk_client = RecordedGeminiClient(rec)
        provider = GeminiProvider(client_factory=lambda timeout=None: sdk_client)
        sleeps = []

        with use_provider(provider):
            with self.assertRaises(AIRateLimitError) as ctx:
                generate_json_response(
                    "Return JSON",
                    "Prompt",
                    max_attempts=3,
                    initial_delay=0.1,
                    jitter=False,
                    _sleep_fn=lambda d: sleeps.append(d),
                )

        self.assertTrue(ctx.exception.retryable)
        self.assertEqual(len(sdk_client.models.calls), 3)
        self.assertEqual(len(sleeps), 2)

    def test_client_replay_truncated_raises_response_format_error(self):
        rec = load_recording("truncated")
        sdk_client = RecordedGeminiClient(rec)
        provider = GeminiProvider(client_factory=lambda timeout=None: sdk_client)

        with use_provider(provider):
            with self.assertRaises(AIResponseFormatError):
                generate_json_response("Return JSON", "Prompt", max_retries=0)

    def test_verify_all_recorded_contracts_and_broken_contract_detection(self):
        summary = verify_all_recorded_contracts(RECORDINGS_DIR)
        self.assertTrue(summary["passed"])
        self.assertEqual(set(summary["scenarios"].keys()), set(REQUIRED_RECORDING_SCENARIOS))

        broken = copy.deepcopy(load_recording("success"))
        broken["response"]["candidates"][0]["finish_reason"] = "UNEXPECTED"
        errors = validate_recording_contract(broken, expected_scenario="success")
        self.assertTrue(any("finish_reason" in err for err in errors))

    def test_cli_verify_and_ci_refresh_guard_and_docs(self):
        verify_proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "refresh_gemini_recordings.py"),
                "--verify-only",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(verify_proc.returncode, 0, msg=verify_proc.stderr or verify_proc.stdout)
        self.assertIn("Verified offline Gemini contract recordings", verify_proc.stdout)

        ci_env = dict(os.environ)
        ci_env["CI"] = "true"
        ci_refresh_proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "refresh_gemini_recordings.py"),
                "--refresh",
            ],
            cwd=str(REPO_ROOT),
            env=ci_env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(ci_refresh_proc.returncode, 0)
        self.assertIn("disallowed in CI", ci_refresh_proc.stderr)

        ci_yml = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("refresh_gemini_recordings.py --verify-only", ci_yml)

        doc_text = (REPO_ROOT / "docs" / "GEMINI_RECORDINGS.md").read_text(encoding="utf-8")
        self.assertIn("refresh_gemini_recordings.py --refresh", doc_text)
        self.assertIn("success.json", doc_text)
        self.assertIn("blocked.json", doc_text)
        self.assertIn("rate_limited.json", doc_text)
        self.assertIn("truncated.json", doc_text)


if __name__ == "__main__":
    unittest.main()
