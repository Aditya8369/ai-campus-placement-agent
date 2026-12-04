import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.llm_provider import (
    FakeLLMProvider,
    GeminiHostedProvider,
    MalformedModelOutputError,
    OllamaLocalProvider,
    generate_validated_json,
    get_active_provider,
    get_provider_info,
)


class TestLLMProviderInterface(unittest.TestCase):
    def test_switch_provider_via_env_without_code_change(self):
        with patch.dict(os.environ, {"LLM_PROVIDER": "gemini"}, clear=False):
            provider = get_active_provider()
            self.assertIsInstance(provider, GeminiHostedProvider)
            info = get_provider_info()
            self.assertEqual(info["provider_id"], "gemini")
            self.assertFalse(info["is_local"])
            self.assertIn("Hosted", info["data_destination"])

        with patch.dict(
            os.environ,
            {
                "LLM_PROVIDER": "ollama",
                "OLLAMA_BASE_URL": "http://localhost:11434",
                "OLLAMA_MODEL": "llama3.1",
            },
            clear=False,
        ):
            provider = get_active_provider()
            self.assertIsInstance(provider, OllamaLocalProvider)
            self.assertEqual(provider.model_name, "llama3.1")
            info = get_provider_info()
            self.assertEqual(info["provider_id"], "ollama")
            self.assertTrue(info["is_local"])
            self.assertIn("Local", info["data_destination"])

    def test_retries_once_when_smaller_model_returns_malformed_output(self):
        fake = FakeLLMProvider(
            responses=[
                "{bad json without closing brace",
                '{"ats_score": 82, "summary": "Solid backend project work."}',
            ]
        )
        result = generate_validated_json(
            fake,
            system_instruction="Respond in JSON.",
            prompt="Analyze resume.",
            required_keys=("ats_score", "summary"),
            max_format_retries=1,
        )
        self.assertEqual(len(fake.calls), 2)
        self.assertIn("FORMAT CORRECTION", fake.calls[1]["prompt"])
        self.assertEqual(result["ats_score"], 82)

    def test_retries_once_when_required_keys_missing_and_raises_friendly_error_if_still_malformed(self):
        fake_missing = FakeLLMProvider(
            responses=[
                '{"ats_score": 70}',  # missing 'summary'
                '{"still_broken": true}',  # still missing required keys
            ]
        )
        with self.assertRaises(MalformedModelOutputError) as ctx:
            generate_validated_json(
                fake_missing,
                system_instruction="Respond in JSON.",
                prompt="Analyze resume.",
                required_keys=("ats_score", "summary"),
                max_format_retries=1,
            )
        self.assertEqual(len(fake_missing.calls), 2)
        self.assertIn("unexpected response format", str(ctx.exception).lower())
        self.assertNotIn("Traceback", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
