import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _ensure_importable_agent_deps():
    """
    Ensure `agents.star_agent` and `agents.interview_agent` can be imported even in
    minimal offline environments without python-dotenv / google-generativeai installed.
    Model calls are mocked cleanly in every test below.
    """
    if "dotenv" not in sys.modules:
        try:
            import dotenv  # noqa: F401
        except ImportError:
            sys.modules["dotenv"] = types.SimpleNamespace(load_dotenv=lambda *a, **kw: None)

    try:
        import prompts  # noqa: F401
    except Exception:
        prompt_mod = types.ModuleType("prompts")

        class _RenderedPrompt:
            def __init__(self, name: str):
                self.name = name
                self.version = "1.0.0"
                self.system_instruction = "System instruction"
                self.user_prompt = "User prompt"

        prompt_mod.render_prompt = lambda name, **kwargs: _RenderedPrompt(name)
        prompt_mod.get_prompt_version = lambda name: "1.0.0"
        sys.modules["prompts"] = prompt_mod

    try:
        from utils import gemini  # noqa: F401
    except Exception:
        gemini_mod = types.ModuleType("utils.gemini")
        gemini_mod.generate_json_response = lambda **kwargs: {}
        gemini_mod.format_ai_error_for_user = lambda err: str(err)
        sys.modules["utils.gemini"] = gemini_mod


_ensure_importable_agent_deps()

import agents.interview_agent as interview_agent_mod  # noqa: E402
import agents.star_agent as star_agent_mod  # noqa: E402
from agents.interview_agent import InterviewAgent  # noqa: E402
from agents.star_agent import StarEvaluationAgent  # noqa: E402


class TestInterviewAgentStarBehavioralEvaluation(unittest.TestCase):
    def setUp(self):
        self.agent = InterviewAgent()

    def test_behavioral_complete_star_marks_all_present_with_no_missing_suggestions(self):
        mocked_response = {
            "technical_accuracy": 86,
            "communication_score": 92,
            "confidence_score": 88,
            "feedback": "Well-structured behavioral response.",
            "suggestions": ["Great concrete impact."],
            "star_analysis": {
                "situation": "present",
                "task": "present",
                "action": "present",
                "result": "present",
                "tip": "Clear outcome quantified cleanly.",
            },
        }
        with patch.object(interview_agent_mod, "generate_json_response", return_value=mocked_response):
            res = self.agent.evaluate_answer(
                question_type="Behavioral",
                question="Tell me about a time you resolved a production outage.",
                answer="During peak traffic our checkout API failed (Situation). I had to restore service within 15 minutes (Task). I traced a DB pool leak and rolled back the faulty config (Action). Uptime recovered in 8 minutes (Result).",
                is_behavioral=True,
            )

        star = res["star_analysis"]
        self.assertIsNotNone(star)
        self.assertEqual(star["present_components"], ["Situation", "Task", "Action", "Result"])
        self.assertEqual(star["missing_components"], [])
        self.assertEqual(star["missing_suggestions"], {})

    def test_behavioral_missing_parts_receive_short_suggestions(self):
        mocked_response = {
            "technical_accuracy": 74,
            "communication_score": 76,
            "confidence_score": 75,
            "feedback": "Strong context and action, missing explicit task and result.",
            "suggestions": [],
            "star_analysis": {
                "situation": "present",
                "task": "missing",
                "action": "present",
                "result": "missing",
                "result_suggestion": "Mention the measurable latency or reliability gain after deployment.",
            },
        }
        with patch.object(interview_agent_mod, "generate_json_response", return_value=mocked_response):
            res = self.agent.evaluate_answer(
                question_type="Behavioral",
                question="Describe a difficult conflict or challenge you solved.",
                answer="When our API slowed down on Friday, I profiled the SQL queries and added an index.",
                is_behavioral=True,
            )

        star = res["star_analysis"]
        self.assertEqual(star["situation"], "present")
        self.assertEqual(star["task"], "missing")
        self.assertEqual(star["action"], "present")
        self.assertEqual(star["result"], "missing")
        self.assertEqual(star["present_components"], ["Situation", "Action"])
        self.assertEqual(star["missing_components"], ["Task", "Result"])
        self.assertIn("Task", star["missing_suggestions"])
        self.assertIn("Result", star["missing_suggestions"])
        self.assertEqual(
            star["missing_suggestions"]["Result"],
            "Mention the measurable latency or reliability gain after deployment.",
        )
        self.assertTrue(len(star["missing_suggestions"]["Task"]) > 10)
        # Missing suggestions are also surfaced in overall suggestions
        self.assertTrue(any("Task:" in s for s in res["suggestions"]))
        self.assertTrue(any("Result:" in s for s in res["suggestions"]))

    def test_technical_questions_are_not_penalized_for_missing_star(self):
        mocked_response = {
            "technical_accuracy": 93,
            "communication_score": 91,
            "confidence_score": 89,
            "feedback": "Accurate explanation of B-Tree indexing and lookup complexity.",
            "suggestions": ["You can also contrast clustered vs non-clustered indexes."],
            "star_analysis": {
                "situation": "missing",
                "task": "missing",
                "action": "missing",
                "result": "missing",
                "tip": "Missing STAR components.",
            },
        }
        with patch.object(interview_agent_mod, "generate_json_response", return_value=mocked_response):
            res = self.agent.evaluate_answer(
                question_type="Technical",
                question="How does B-Tree indexing speed up database lookups?",
                answer="B-Trees keep keys sorted in balanced multi-way nodes so lookups traverse O(log n) pages with sequential disk/buffer reads.",
                is_behavioral=False,
            )

        self.assertEqual(res["technical_accuracy"], 93)
        self.assertEqual(res["communication_score"], 91)
        self.assertEqual(res["confidence_score"], 89)
        self.assertIsNone(res["star_analysis"])
        self.assertFalse(res["star_method_analysis"]["applicable"])
        self.assertNotIn("STAR", res["structure"])


class TestStarEvaluationAgentComponentFeedback(unittest.TestCase):
    def setUp(self):
        self.star_agent = StarEvaluationAgent()

    def test_mocked_star_model_marks_present_and_suggests_missing_parts(self):
        mocked_llm = {
            "star_score": 68,
            "situation": {"present": True, "score": 85, "feedback": "Good setup.", "excerpt": "During lab..."},
            "task": {"present": False, "score": 30, "suggestion": "State what goal or deadline you owned.", "excerpt": ""},
            "action": {"present": True, "score": 90, "feedback": "Concrete debugging.", "excerpt": "I isolated..."},
            "result": {"present": False, "score": 25, "feedback": "No result stated.", "excerpt": ""},
            "coaching": {"strengths": ["Clear debugging narrative"], "improvements": [], "suggested_star_rewrite": "..."},
        }
        with patch.object(star_agent_mod, "generate_json_response", return_value=mocked_llm):
            res = self.star_agent.evaluate_star(
                question="Tell me about a time a project deployment failed.",
                answer="During my internship project our staging build failed so I isolated the dependency conflict and patched the lockfile.",
                question_type="Behavioral",
            )

        self.assertTrue(res["applicable"])
        self.assertEqual(res["present_components"], ["Situation", "Action"])
        self.assertEqual(res["missing_components"], ["Task", "Result"])
        self.assertEqual(res["missing_suggestions"]["Task"], "State what goal or deadline you owned.")
        self.assertIn("Result", res["missing_suggestions"])

    def test_technical_question_returns_neutral_unpenalized_response_without_llm_call(self):
        with patch.object(star_agent_mod, "generate_json_response", side_effect=AssertionError("LLM must not be called for technical STAR skip")):
            res = self.star_agent.evaluate_star(
                question="Explain the difference between TCP and UDP.",
                answer="TCP guarantees ordered reliable delivery using three-way handshake and congestion control whereas UDP sends lightweight datagrams without handshakes.",
                question_type="Technical",
            )

        self.assertFalse(res["applicable"])
        self.assertIsNone(res["star_score"])
        self.assertEqual(res["present_components"], [])
        self.assertEqual(res["missing_components"], [])
        self.assertEqual(res["missing_suggestions"], {})
        self.assertEqual(res["coaching"]["improvements"], [])


class TestUiAndRouteWiring(unittest.TestCase):
    def test_route_and_ui_handle_missing_suggestions_and_skip_technical_star_penalty(self):
        route_src = (REPO_ROOT / "routes/interview.py").read_text(encoding="utf-8")
        self.assertIn("if is_behav:", route_src)
        self.assertIn('evaluation_results["star_evaluation"] = None', route_src)

        html = (REPO_ROOT / "templates/interview.html").read_text(encoding="utf-8")
        self.assertIn("star-missing-suggestions", html)
        self.assertIn("applicable is not sameas false", html)

        for js_path in ("static/js/modules/interview.js", "static/js/script.js"):
            js = (REPO_ROOT / js_path).read_text(encoding="utf-8")
            self.assertIn("star-missing-suggestions", js)
            self.assertIn("se.applicable !== false", js)


if __name__ == "__main__":
    unittest.main()
