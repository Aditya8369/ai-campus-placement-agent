import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import config
from scripts import measure_score_spread
from utils.gemini import generate_json_response
from utils.llm.base import LLMRequest
from utils.llm.fake_provider import FakeLLMProvider
from utils.llm.gemini_provider import GeminiProvider
from utils.llm.openai_provider import OpenAICompatibleProvider
from utils.llm.service import _resolve_generation_settings, use_provider
from utils.score_stability import (
    compute_score_spread,
    get_generation_settings,
    run_repeat_score_benchmark,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class ScoreConsistency2003Tests(unittest.TestCase):
    def test_config_exposes_explicit_deterministic_defaults_and_spread_target(self):
        self.assertEqual(config.GEMINI_TEMPERATURE, 0.0)
        self.assertEqual(config.AI_TEMPERATURE, 0.0)
        self.assertEqual(config.GEMINI_TOP_P, 0.1)
        self.assertEqual(config.AI_TOP_P, 0.1)
        self.assertEqual(config.ANALYSIS_MAX_SCORE_SPREAD, 3.0)

        settings = get_generation_settings()
        self.assertEqual(settings["temperature"], 0.0)
        self.assertEqual(settings["top_p"], 0.1)
        self.assertEqual(settings["max_score_spread"], 3.0)

    def test_generation_settings_clamping_and_overrides(self):
        temp, top_p = _resolve_generation_settings(temperature=-0.5, top_p=5.0)
        self.assertEqual(temp, 0.0)
        self.assertEqual(top_p, 1.0)

        with mock.patch.object(config, "AI_TEMPERATURE", 0.15), mock.patch.object(
            config, "AI_TOP_P", 0.4
        ):
            temp2, top_p2 = _resolve_generation_settings()
            self.assertEqual(temp2, 0.15)
            self.assertEqual(top_p2, 0.4)

    def test_gemini_and_openai_providers_receive_explicit_temperature_and_top_p(self):
        gemini = GeminiProvider()
        req = LLMRequest(
            prompt="Evaluate resume",
            system_instruction="Return JSON",
            temperature=0.05,
            top_p=0.15,
        )
        cfg = gemini._build_generate_config(req, json_mode=True)
        if isinstance(cfg, dict):
            self.assertEqual(cfg["temperature"], 0.05)
            self.assertEqual(cfg["top_p"], 0.15)
        else:
            self.assertEqual(cfg.temperature, 0.05)
            self.assertEqual(cfg.top_p, 0.15)

        captured_bodies = []

        def fake_urlopen(http_req, timeout):
            captured_bodies.append(json.loads(http_req.data.decode("utf-8")))
            return json.dumps(
                {
                    "model": "gpt-4o-mini",
                    "choices": [{"message": {"content": '{"ats_score": 85}'}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                }
            )

        openai_provider = OpenAICompatibleProvider(
            api_key="sk-test-1234567890",
            base_url="https://api.example.invalid/v1",
            model="gpt-4o-mini",
            http_opener=fake_urlopen,
        )
        openai_provider.generate_json(req)
        self.assertEqual(len(captured_bodies), 1)
        self.assertEqual(captured_bodies[0]["temperature"], 0.05)
        self.assertEqual(captured_bodies[0]["top_p"], 0.15)

    def test_generate_json_response_threads_temperature_and_top_p_to_provider(self):
        fake = FakeLLMProvider(default_response={"ats_score": 88})
        with use_provider(fake):
            out = generate_json_response(
                "System",
                "Evaluate candidate resume",
                temperature=0.0,
                top_p=0.1,
                max_retries=0,
            )
        self.assertEqual(out, {"ats_score": 88})
        self.assertEqual(len(fake.calls), 1)
        self.assertEqual(fake.calls[0]["temperature"], 0.0)
        self.assertEqual(fake.calls[0]["top_p"], 0.1)

    def test_compute_score_spread_and_repeat_benchmark_pass_and_fail(self):
        stats = compute_score_spread([80, 82, 81])
        self.assertEqual(stats["min"], 80.0)
        self.assertEqual(stats["max"], 82.0)
        self.assertEqual(stats["spread"], 2.0)
        self.assertEqual(stats["count"], 3)

        pass_report = run_repeat_score_benchmark(
            runs=5,
            mode="mock",
            temperature=0.0,
            top_p=0.1,
            max_spread=3.0,
        )
        self.assertTrue(pass_report["passed"])
        self.assertEqual(pass_report["max_observed_spread"], 0.0)
        self.assertEqual(len(pass_report["per_run"]), 5)
        self.assertTrue(
            all(
                call["temperature"] == 0.0 and call["top_p"] == 0.1
                for call in pass_report["provider_calls"]
            )
        )

        fail_report = run_repeat_score_benchmark(
            runs=5,
            mode="mock",
            temperature=0.7,
            top_p=0.95,
            max_spread=3.0,
        )
        self.assertFalse(fail_report["passed"])
        self.assertGreater(fail_report["max_observed_spread"], 3.0)

    def test_cli_script_reports_spread_and_docs_exist(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "measure_score_spread.py"),
                "--runs",
                "4",
                "--mode",
                "mock",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)
        self.assertIn("Score Consistency Report (#2003) [PASS]", proc.stdout)
        self.assertIn("temperature=0.0", proc.stdout)
        self.assertIn("top_p=0.1", proc.stdout)
        self.assertIn("Max observed spread: 0.0 (target <= 3.0) -> PASS", proc.stdout)

        doc_text = (REPO_ROOT / "docs" / "SCORE_CONSISTENCY.md").read_text(encoding="utf-8")
        self.assertIn("AI_TEMPERATURE", doc_text)
        self.assertIn("AI_TOP_P", doc_text)
        self.assertIn("ANALYSIS_MAX_SCORE_SPREAD", doc_text)
        self.assertIn("<= 3.0", doc_text)
        self.assertIn("measure_score_spread.py", doc_text)


if __name__ == "__main__":
    unittest.main()
