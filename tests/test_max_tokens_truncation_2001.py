import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from utils.gemini import (
    AIOutputTruncatedError,
    generate_json_response,
    generate_text_response,
    is_truncated_finish_reason,
    stream_json_response_sections,
)
from utils.llm.base import LLMResponse
from utils.llm.fake_provider import FakeLLMProvider
from utils.llm.gemini_provider import GeminiProvider
from utils.llm.openai_provider import OpenAICompatibleProvider
from utils.llm.service import _build_smaller_prompt_for_truncation_retry, use_provider


REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_gemini_sdk_response(text: str, finish_reason: str = "STOP"):
    return SimpleNamespace(
        text=text,
        prompt_feedback=SimpleNamespace(block_reason=None, safety_ratings=[]),
        candidates=[
            SimpleNamespace(
                finish_reason=finish_reason,
                content=SimpleNamespace(role="model", parts=[SimpleNamespace(text=text)]),
            )
        ],
        usage_metadata=SimpleNamespace(
            prompt_token_count=120,
            candidates_token_count=45,
            total_token_count=165,
        ),
    )


class MaxTokensTruncation2001Tests(unittest.TestCase):
    def test_finish_reason_checked_on_gemini_and_openai_calls(self):
        self.assertTrue(is_truncated_finish_reason("MAX_TOKENS"))
        self.assertTrue(is_truncated_finish_reason("FINISH_REASON_MAX_TOKENS"))
        self.assertTrue(is_truncated_finish_reason("length"))
        self.assertFalse(is_truncated_finish_reason("STOP"))

        fake_client = SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda model=None, contents=None, config=None: _make_gemini_sdk_response(
                    '{"resume_analysis": {"ats_score": 82', finish_reason="MAX_TOKENS"
                )
            )
        )
        gemini = GeminiProvider(client_factory=lambda timeout=None: fake_client)
        with use_provider(gemini):
            with self.assertRaises(AIOutputTruncatedError) as ctx:
                generate_json_response(
                    "Return JSON",
                    "Candidate resume " + ("details " * 40),
                    retry_on_truncation=False,
                    max_retries=0,
                )
        self.assertEqual(ctx.exception.finish_reason, "MAX_TOKENS")
        self.assertIn("token limit", ctx.exception.user_friendly_message.lower())

        openai_provider = OpenAICompatibleProvider(
            api_key="sk-test-1234567890abcd",
            base_url="https://api.example.invalid/v1",
            http_opener=lambda req, timeout: json.dumps(
                {
                    "choices": [
                        {
                            "finish_reason": "length",
                            "message": {"content": '{"resume_analysis": {"ats_score": 77'},
                        }
                    ]
                }
            ),
        )
        with use_provider(openai_provider):
            with self.assertRaises(AIOutputTruncatedError) as octx:
                generate_json_response(
                    "Return JSON",
                    "Candidate resume " + ("details " * 40),
                    retry_on_truncation=False,
                    max_retries=0,
                )
        self.assertEqual(octx.exception.finish_reason, "LENGTH")

    def test_truncated_output_retries_with_smaller_request_and_succeeds(self):
        long_prompt = "Evaluate this detailed resume:\n" + ("Built scalable Flask & PostgreSQL APIs. " * 25)
        compacted = _build_smaller_prompt_for_truncation_retry(long_prompt)
        self.assertLess(len(compacted), len(long_prompt))

        captured_prompts = []

        class _MaxTokensThenStopModels:
            def __init__(self):
                self.count = 0

            def generate_content(self, model=None, contents=None, config=None):
                self.count += 1
                captured_prompts.append(contents)
                if self.count == 1:
                    return _make_gemini_sdk_response(
                        '{"resume_analysis": {"ats_score": 80',
                        finish_reason="MAX_TOKENS",
                    )
                return _make_gemini_sdk_response(
                    '{"resume_analysis": {"ats_score": 85}, "job_match": {"match_percentage": 82}}',
                    finish_reason="STOP",
                )

        sdk_client = SimpleNamespace(models=_MaxTokensThenStopModels())
        gemini = GeminiProvider(client_factory=lambda timeout=None: sdk_client)

        with use_provider(gemini):
            result = generate_json_response(
                "Return JSON",
                long_prompt,
                max_retries=1,
            )

        self.assertEqual(result["resume_analysis"]["ats_score"], 85)
        self.assertEqual(result["job_match"]["match_percentage"], 82)
        self.assertEqual(len(captured_prompts), 2)
        self.assertLess(len(captured_prompts[1]), len(captured_prompts[0]))

    def test_partial_json_from_max_tokens_is_never_returned_as_complete_result(self):
        # Even if raw text is auto-repairable JSON, finish_reason=MAX_TOKENS must block partial output.
        repairable_partial_json = '{"resume_analysis": {"ats_score": 81, "skills": ["Python", "SQL"'
        calls = {"n": 0}

        def _always_truncated_models(model=None, contents=None, config=None):
            calls["n"] += 1
            return _make_gemini_sdk_response(repairable_partial_json, finish_reason="MAX_TOKENS")

        sdk_client = SimpleNamespace(
            models=SimpleNamespace(generate_content=_always_truncated_models)
        )
        gemini = GeminiProvider(client_factory=lambda timeout=None: sdk_client)

        with use_provider(gemini):
            with self.assertRaises(AIOutputTruncatedError) as ctx:
                generate_json_response(
                    "Return JSON",
                    "Candidate resume text " * 20,
                )

        self.assertEqual(calls["n"], 2)  # Initial attempt + 1 smaller compacted retry
        self.assertIn("partial output was discarded", ctx.exception.user_friendly_message.lower())

        # Verify generate_text_response also checks MAX_TOKENS finish_reason
        fake_text = FakeLLMProvider(
            responses=[
                LLMResponse(text="Cut off sentence...", finish_reason="MAX_TOKENS", truncated=True)
            ]
        )
        with use_provider(fake_text):
            with self.assertRaises(AIOutputTruncatedError):
                generate_text_response(
                    "Summarize",
                    "Candidate details",
                    retry_on_truncation=False,
                    max_retries=0,
                )

    def test_streaming_max_tokens_reports_clear_error_notice(self):
        chunks = [
            SimpleNamespace(
                text='{"resume_analysis": {"ats_score": 80}, ',
                prompt_feedback=SimpleNamespace(block_reason=None),
                candidates=[SimpleNamespace(finish_reason=None)],
            ),
            SimpleNamespace(
                text='"job_match": {"match_percentage": 75',
                prompt_feedback=SimpleNamespace(block_reason=None),
                candidates=[SimpleNamespace(finish_reason="MAX_TOKENS")],
            ),
        ]
        sdk_client = SimpleNamespace(
            models=SimpleNamespace(
                generate_content_stream=lambda model=None, contents=None, config=None: iter(chunks)
            )
        )
        gemini = GeminiProvider(client_factory=lambda timeout=None: sdk_client)

        with use_provider(gemini):
            events = list(stream_json_response_sections("Return JSON", "Analyze candidate"))

        event_types = [name for name, _ in events]
        self.assertIn("resume_analysis", event_types)
        self.assertIn("_stream_error", event_types)
        err_payload = dict(events)["_stream_error"]
        self.assertTrue(err_payload["truncated"])
        self.assertTrue(err_payload["partial_discarded"])
        self.assertEqual(err_payload["finish_reason"], "MAX_TOKENS")
        self.assertIn("token limit", err_payload["error"].lower())

    def test_coordinator_propagates_output_truncated_error_without_expanding_prompt(self):
        src = (REPO_ROOT / "agents" / "coordinator.py").read_text(encoding="utf-8")
        self.assertIn("except AIOutputTruncatedError:", src)


if __name__ == "__main__":
    unittest.main()
