from pathlib import Path
import re
import unittest
from typing import Any, Dict, Tuple

from analyzers.base import BaseAnalyzer
from analyzers.pipeline import AnalyzerPipeline
from analyzers.registry import AnalyzerRegistry


REPO_ROOT = Path(__file__).resolve().parent.parent


class _HealthyAnalyzer(BaseAnalyzer):
    name = "healthy_section"
    required_inputs: Tuple[str, ...] = ("resume_text",)
    result_schema: Dict[str, Any] = {"type": dict, "required_keys": ("ok", "length")}
    auto_register = False

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {"ok": True, "length": len(context["resume_text"])}


class _FailingAnalyzer(BaseAnalyzer):
    name = "failing_section"
    required_inputs: Tuple[str, ...] = ("resume_text",)
    result_schema: Dict[str, Any] = {"type": dict, "required_keys": ("value",)}
    auto_register = False

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        raise RuntimeError("boom in failing_section")


class _BadSchemaAnalyzer(BaseAnalyzer):
    name = "bad_schema_section"
    required_inputs: Tuple[str, ...] = ()
    result_schema: Dict[str, Any] = {"type": dict, "required_keys": ("expected_key",)}
    auto_register = False

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {"wrong_key": 123}


class AnalyzerPipelineTests(unittest.TestCase):
    def test_registry_discovers_builtin_analyzers(self):
        registry = AnalyzerRegistry()
        discovered = registry.discover("analyzers")
        expected = {
            "resume_analysis",
            "job_match",
            "skill_gap",
            "learning_roadmap",
            "interview_questions",
            "skill_evidence_mapping",
            "ats_breakdown",
        }
        self.assertTrue(expected.issubset(set(discovered)))
        for name in expected:
            self.assertTrue(registry.has(name))

    def test_pipeline_runs_only_selected_analyzers(self):
        registry = AnalyzerRegistry()
        registry.register(_HealthyAnalyzer())
        registry.register(_FailingAnalyzer())

        pipeline = AnalyzerPipeline(registry)
        result = pipeline.run({"resume_text": "Python Flask"}, selected=["healthy_section"])

        self.assertEqual(list(result.sections.keys()), ["healthy_section"])
        self.assertEqual(result.section_status["healthy_section"], "available")
        self.assertEqual(result.sections["healthy_section"], {"ok": True, "length": 12})
        self.assertEqual(result.section_errors, {})

    def test_pipeline_isolates_failures_to_own_section(self):
        registry = AnalyzerRegistry()
        registry.register(_HealthyAnalyzer())
        registry.register(_FailingAnalyzer())

        pipeline = AnalyzerPipeline(registry)
        result = pipeline.run(
            {"resume_text": "Python Flask"},
            selected=["failing_section", "healthy_section"],
        )

        # Failing analyzer records error only in its own section
        self.assertEqual(result.section_status["failing_section"], "unavailable")
        self.assertEqual(result.section_errors["failing_section"], "boom in failing_section")
        self.assertEqual(result.sections["failing_section"]["status"], "unavailable")
        self.assertEqual(result.sections["failing_section"]["error"], "boom in failing_section")

        # Healthy analyzer still succeeds without error
        self.assertEqual(result.section_status["healthy_section"], "available")
        self.assertNotIn("healthy_section", result.section_errors)
        self.assertEqual(result.sections["healthy_section"], {"ok": True, "length": 12})

    def test_pipeline_validates_result_schema_and_required_inputs(self):
        registry = AnalyzerRegistry()
        registry.register(_HealthyAnalyzer())
        registry.register(_BadSchemaAnalyzer())

        pipeline = AnalyzerPipeline(registry)
        # Missing resume_text for healthy_section + bad schema for bad_schema_section
        result = pipeline.run({}, selected=["healthy_section", "bad_schema_section"])

        self.assertEqual(result.section_status["healthy_section"], "unavailable")
        self.assertIn("missing required input", result.section_errors["healthy_section"])
        self.assertEqual(result.section_status["bad_schema_section"], "unavailable")
        self.assertIn("Missing required keys", result.section_errors["bad_schema_section"])

    def test_builtin_deterministic_analyzers_produce_expected_sections(self):
        registry = AnalyzerRegistry()
        registry.discover("analyzers")
        pipeline = AnalyzerPipeline(registry)

        context = {
            "company_name": "Google",
            "resume_text": "Built Python and Flask REST APIs with SQL databases and Docker.",
            "sanitized_resume": "Built Python and Flask REST APIs with SQL databases and Docker.",
            "validated_blocks": {
                "resume_analysis": {
                    "ats_score": 82,
                    "summary": "Strong backend fundamentals.",
                    "strengths": ["Python", "Flask"],
                    "weaknesses": ["Add metrics"],
                },
                "job_match": {
                    "match_percentage": 78,
                    "matched_skills": ["Python", "Flask", "SQL"],
                    "missing_skills": ["Kubernetes"],
                },
                "skill_gap": [
                    {
                        "skill": "Kubernetes",
                        "importance": "High",
                        "difficulty": "Medium",
                        "learning_time": "2 weeks",
                        "learning_resource": "Kubernetes docs",
                        "project_suggestion": "Deploy Flask app to k8s",
                        "priority": "High",
                    }
                ],
                "learning_roadmap": [],
            },
            "section_status": {
                "resume_analysis": "available",
                "job_match": "available",
                "skill_gap": "available",
                "learning_roadmap": "available",
            },
        }

        result = pipeline.run(
            context,
            selected=["resume_analysis", "job_match", "skill_gap", "learning_roadmap"],
        )

        self.assertEqual(result.section_errors, {})
        self.assertEqual(result.sections["resume_analysis"]["ats_score"], 82)
        self.assertEqual(result.sections["job_match"]["match_percentage"], 78)
        self.assertEqual(len(result.sections["skill_gap"]), 1)
        self.assertEqual(result.sections["skill_gap"][0]["skill"], "Kubernetes")
        self.assertIsInstance(result.sections["learning_roadmap"], list)

    def test_developer_guide_example_works_as_written(self):
        guide_path = REPO_ROOT / "docs" / "ANALYZER_DEVELOPMENT_GUIDE.md"
        self.assertTrue(guide_path.is_file(), "Missing docs/ANALYZER_DEVELOPMENT_GUIDE.md")

        guide_text = guide_path.read_text(encoding="utf-8")
        code_blocks = re.findall(r"```python\n(.*?)```", guide_text, flags=re.DOTALL)
        self.assertGreaterEqual(len(code_blocks), 2, "Expected example analyzer and runner snippets in guide")

        namespace: Dict[str, Any] = {}
        exec(code_blocks[0], namespace)
        self.assertIn("WordCountAnalyzer", namespace)

        # Register into an isolated registry and run via AnalyzerPipeline
        registry = AnalyzerRegistry()
        registry.register(namespace["WordCountAnalyzer"])
        pipeline = AnalyzerPipeline(registry)
        result = pipeline.run(
            {"resume_text": "Python developer with Flask and SQL experience"},
            selected=["word_count"],
        )
        self.assertEqual(result.section_status["word_count"], "available")
        self.assertEqual(
            result.sections["word_count"],
            {"word_count": 7, "character_count": 46},
        )


if __name__ == "__main__":
    unittest.main()
