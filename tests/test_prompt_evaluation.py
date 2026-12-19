import json
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import prompts
from utils.prompt_eval_runner import (
    FakePromptProvider,
    PROMPT_SPECS,
    check_fixture_has_no_real_pii,
    evaluate_all_resume_cases,
    get_provider,
    load_eval_fixtures,
    validate_analysis_output,
    validate_prompt_template_contract,
)


class TestPromptEvaluationSuite(unittest.TestCase):
    def test_fixture_count_and_no_real_pii(self):
        fixtures = load_eval_fixtures()
        cases = fixtures.get("cases", [])
        self.assertGreaterEqual(len(cases), 10)
        self.assertLessEqual(len(cases), 15)

        for case in cases:
            violations = check_fixture_has_no_real_pii(case)
            self.assertEqual(
                violations,
                [],
                f"Fixture {case.get('id')} has real-looking PII: {violations}",
            )

    def test_runs_without_api_key_using_fake_provider(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "PROMPT_EVAL_LIVE": ""}, clear=False):
            provider = get_provider()
            self.assertIsInstance(provider, FakePromptProvider)
            summary = evaluate_all_resume_cases(provider=provider)
            self.assertGreaterEqual(summary["total_cases"], 10)
            self.assertTrue(
                summary["all_passed"],
                f"Expected all cases to pass, failures: {[r for r in summary['results'] if not r['passed']]}",
            )

    def test_all_registered_prompts_are_versioned_and_valid(self):
        versions = prompts.get_all_prompt_versions()
        for key in PROMPT_SPECS:
            self.assertIn(key, versions, f"Prompt '{key}' missing from PROMPT_VERSIONS")
            errors = validate_prompt_template_contract(key)
            self.assertEqual(errors, [], f"Contract errors for '{key}': {errors}")

    def test_matched_skills_must_appear_in_input_resume(self):
        fixtures = load_eval_fixtures()
        case = fixtures["cases"][0]
        provider = FakePromptProvider()
        rendered = prompts.ANALYSIS_USER_PROMPT_TEMPLATE.format(
            **prompts.wrap_user_data_blocks(
                {
                    "company_name": case["company_name"],
                    "company_details": case["company_details"],
                    "job_description": case["job_description"],
                    "resume_text": case["resume_text"],
                }
            )
        )
        raw = provider.generate(prompts.ANALYSIS_SYSTEM_INSTRUCTION, rendered)
        payload = json.loads(raw)

        # Inject a hallucinated skill not present in resume_text
        payload["job_match"]["matched_skills"].append("Kubernetes")
        passed, errors, _ = validate_analysis_output(json.dumps(payload), case)
        self.assertFalse(passed)
        self.assertTrue(any("Kubernetes" in err for err in errors))

    def test_breaking_prompt_output_format_fails_evaluation(self):
        # 1. Break JSON format inside prompt template (trailing comma)
        broken_system = prompts.ANALYSIS_SYSTEM_INSTRUCTION.replace(
            '"overall_recommendation": "Main recommended action path for the student."',
            '"overall_recommendation": "Main recommended action path for the student.",',
        )
        contract_errors = validate_prompt_template_contract("analysis", system_instruction=broken_system)
        self.assertTrue(contract_errors, "Broken JSON in prompt template must fail contract validation")

        with patch.object(prompts, "ANALYSIS_SYSTEM_INSTRUCTION", broken_system):
            summary = evaluate_all_resume_cases(provider=FakePromptProvider())
            self.assertFalse(summary["all_passed"])
            self.assertEqual(summary["failed_cases"], summary["total_cases"])

    def test_removing_required_field_from_prompt_fails_evaluation(self):
        # Remove ats_score from the prompt's schema
        broken_system = prompts.ANALYSIS_SYSTEM_INSTRUCTION.replace('    "ats_score": 75,\n', "")
        contract_errors = validate_prompt_template_contract("analysis", system_instruction=broken_system)
        self.assertEqual(contract_errors, [])  # still valid JSON, but missing ats_score!

        with patch.object(prompts, "ANALYSIS_SYSTEM_INSTRUCTION", broken_system):
            summary = evaluate_all_resume_cases(provider=FakePromptProvider())
            self.assertFalse(summary["all_passed"])
            self.assertTrue(
                all(
                    any("ats_score" in err for err in r["errors"])
                    for r in summary["results"]
                )
            )


if __name__ == "__main__":
    unittest.main()
