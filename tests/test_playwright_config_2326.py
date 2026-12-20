"""
Unit & configuration tests for Issue #2326:
- Configuration-driven deterministic AI stub (`LLM_PROVIDER=stub`, `AI_STUB_ENABLED=true`)
- Playwright browser test coverage (upload, stubbed analysis, dashboard view, report download)
- Zero sleep stability checks and CI caching + failure trace configuration
"""

from __future__ import annotations

import ast
import importlib.machinery
import importlib.util
import json
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

# Minimal dotenv stub ONLY when running under stripped system Python without python-dotenv
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.__spec__ = importlib.machinery.ModuleSpec("dotenv", None)
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import config  # noqa: E402
from utils.gemini import (  # noqa: E402
    build_gemini_client,
    generate_json_response,
    generate_text_response,
    get_gemini_client,
    is_ai_configured,
)
from utils.llm.fake_provider import FakeLLMProvider  # noqa: E402
from utils.llm.gemini_provider import StubGeminiClient  # noqa: E402
from utils.llm.service import get_configured_provider_name, get_provider  # noqa: E402
from utils.llm_provider import get_active_provider, get_active_provider_name  # noqa: E402
from utils.startup_config_validator import VALID_AI_PROVIDERS  # noqa: E402


class TestDeterministicAIStubViaConfiguration(unittest.TestCase):
    def test_stub_provider_selectable_by_env_and_flag_without_api_key(self) -> None:
        self.assertIn("stub", VALID_AI_PROVIDERS)
        self.assertIn("fake", VALID_AI_PROVIDERS)

        for env_patch in (
            {"LLM_PROVIDER": "stub", "AI_PROVIDER": "stub", "GEMINI_API_KEY": ""},
            {"LLM_PROVIDER": "gemini", "AI_STUB_ENABLED": "true", "GEMINI_API_KEY": ""},
            {"USE_AI_STUB": "1", "GEMINI_API_KEY": ""},
        ):
            with self.subTest(env_patch=env_patch):
                with mock.patch.dict(os.environ, env_patch, clear=False):
                    self.assertIn(get_configured_provider_name(), ("fake", "stub"))
                    self.assertIsInstance(get_provider(), FakeLLMProvider)
                    self.assertTrue(is_ai_configured())
                    self.assertEqual(get_active_provider_name(), "fake")
                    self.assertEqual(getattr(get_active_provider(), "provider_id", ""), "fake")

                    client = get_gemini_client()
                    self.assertIsInstance(client, StubGeminiClient)
                    self.assertIsInstance(build_gemini_client(), StubGeminiClient)

    def test_stub_provider_respects_ai_stub_response_and_generates_deterministic_json(self) -> None:
        custom_payload = {
            "resume_analysis": {"ats_score": 91, "summary": "Deterministic CI summary"},
            "job_match": {"match_percentage": 88, "matched_skills": ["Python"], "missing_skills": []},
            "skill_gap": [],
            "learning_roadmap": [],
            "interview_questions": {"hr": ["Intro?"], "technical": ["SQL?"], "behavioral": ["Team?"]},
            "overall_recommendation_summary": "Ready for interviews.",
        }
        with mock.patch.dict(
            os.environ,
            {
                "LLM_PROVIDER": "stub",
                "AI_STUB_ENABLED": "true",
                "AI_STUB_RESPONSE": json.dumps(custom_payload),
                "GEMINI_API_KEY": "",
            },
            clear=False,
        ):
            parsed = generate_json_response(
                system_instruction="Evaluate resume",
                prompt="Candidate resume text",
                feature="analysis",
            )
            self.assertEqual(parsed["resume_analysis"]["ats_score"], 91)
            self.assertEqual(parsed["job_match"]["match_percentage"], 88)

            txt_resp = generate_text_response(system_instruction="Help", prompt="Explain OOP")
            self.assertTrue(isinstance(txt_resp.text, str) and len(txt_resp.text) > 0)

    def test_stub_client_supports_models_generate_content(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"AI_PROVIDER": "stub", "AI_STUB_ENABLED": "true", "GEMINI_API_KEY": ""},
            clear=False,
        ):
            client = get_gemini_client()
            resp = client.models.generate_content(model="fake-llm-v1", contents="Analyze my resume")
            self.assertTrue(resp.text)
            self.assertTrue(resp.candidates)


class TestPlaywrightE2EContractAndCI(unittest.TestCase):
    def test_playwright_journey_covers_full_path_uses_config_stub_and_has_no_sleeps(self) -> None:
        e2e_path = REPO_ROOT / "tests" / "test_playwright_student_journey.py"
        src = e2e_path.read_text(encoding="utf-8")

        # Must configure AI stub via config/env, not monkeypatching get_gemini_client
        self.assertIn("LLM_PROVIDER", src)
        self.assertIn("AI_STUB_ENABLED", src)
        self.assertNotIn("utils.gemini.get_gemini_client", src)

        # Must cover upload, analysis, dashboard result display, and report download
        self.assertIn("#resumeInput", src)
        self.assertIn("#btnSubmitAnalysis", src)
        self.assertIn("#btnConfirmAnalysisReview", src)
        self.assertIn("/dashboard/", src)
        self.assertIn("expect_download", src)
        self.assertIn("/download/", src)
        self.assertIn("#btnDownloadMarkdownNav", src)
        self.assertIn("#btnDownloadJsonNav", src)
        self.assertIn('%PDF-', src)

        # Zero time.sleep / wait_for_timeout calls for stability & speed
        self.assertNotIn("wait_for_timeout", src)
        tree = ast.parse(src, filename=str(e2e_path))
        sleep_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and (
                (isinstance(node.func, ast.Attribute) and node.func.attr == "sleep")
                or (isinstance(node.func, ast.Name) and node.func.id == "sleep")
            )
        ]
        self.assertEqual(sleep_calls, [], "Playwright test must not use sleep()")

    def test_ci_workflow_caches_playwright_browsers_and_uploads_traces(self) -> None:
        ci_text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("playwright-e2e:", ci_text)
        self.assertIn("actions/cache@", ci_text)
        self.assertIn("~/.cache/ms-playwright", ci_text)
        self.assertIn("LLM_PROVIDER: stub", ci_text)
        self.assertIn("AI_STUB_ENABLED:", ci_text)
        self.assertIn("--tracing=retain-on-failure", ci_text)
        self.assertIn("--screenshot=only-on-failure", ci_text)
        self.assertIn("playwright-failure-artifacts", ci_text)


if __name__ == "__main__":
    unittest.main()
