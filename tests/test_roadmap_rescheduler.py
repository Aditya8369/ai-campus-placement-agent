import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.roadmap_rescheduler import (  # noqa: E402
    extract_skill_priorities,
    reschedule_roadmap,
)

try:
    from routes import create_app  # noqa: E402

    HAS_FLASK = True
except ImportError:
    create_app = None
    HAS_FLASK = False


def _sample_six_week_plan():
    return [
        {
            "week": "Week 1",
            "week_number": 1,
            "skills": ["Python"],
            "priority": "High",
            "estimated_hours": 10,
            "topics": [
                "Python data types & OOP",
                "Context managers & file handling",
                "Pytest unit testing",
                "Standard library modules",
            ],
            "practice_task": "Build CLI tracker with pytest tests",
            "revision_tasks": ["Review Python syntax flashcards", "Re-read notes"],
        },
        {
            "week": "Week 2",
            "week_number": 2,
            "skills": ["SQL"],
            "priority": "High",
            "estimated_hours": 10,
            "topics": [
                "Relational modeling & constraints",
                "INNER/OUTER JOINs and CTEs",
                "Window functions",
                "EXPLAIN query plans",
            ],
            "practice_task": "Write 6 SQL analytical queries",
            "revision_tasks": ["Flashcard review for JOIN types"],
        },
        {
            "week": "Week 3",
            "week_number": 3,
            "skills": ["System Design"],
            "priority": "High",
            "estimated_hours": 10,
            "topics": [
                "Load balancing & caching",
                "Database sharding basics",
                "Rate limiting",
            ],
            "practice_task": "Design a URL shortener architecture",
            "revision_tasks": ["Summarize caching tradeoffs"],
        },
        {
            "week": "Week 4",
            "week_number": 4,
            "skills": ["React"],
            "priority": "Medium",
            "estimated_hours": 10,
            "topics": ["JSX & state", "Hooks & Context API", "Form state"],
            "practice_task": "Build task dashboard widget",
            "revision_tasks": ["Review React hooks lifecycle"],
        },
        {
            "week": "Week 5",
            "week_number": 5,
            "skills": ["Redis"],
            "priority": "Medium",
            "estimated_hours": 10,
            "topics": ["Key-value data structures", "Cache eviction policies"],
            "practice_task": "Add Redis caching to demo API",
            "revision_tasks": ["Re-solve cache invalidation quiz"],
        },
        {
            "week": "Week 6",
            "week_number": 6,
            "skills": ["Kafka"],
            "priority": "Low",
            "estimated_hours": 10,
            "topics": ["Producer/consumer basics", "Topic partitioning"],
            "practice_task": "Stream demo events locally",
            "revision_tasks": ["Full 6-week general mock revision", "Optional reading"],
        },
    ]


def _collect_all_skills(plan):
    found = set()
    for wk in plan:
        for sk in wk.get("skills") or []:
            found.add(sk.lower())
    return found


class TestDeterministicRoadmapRescheduler(unittest.TestCase):
    HIGH_GAPS = ["Python", "SQL", "System Design"]

    def test_reschedule_1_week_lost_keeps_high_priority_and_preserves_original(self):
        original = _sample_six_week_plan()
        snapshot = copy.deepcopy(original)

        res = reschedule_roadmap(
            original,
            weeks_lost=1,
            available_hours_per_week=10,
            high_priority_skills=self.HIGH_GAPS,
        )

        self.assertTrue(res["success"])
        self.assertEqual(res["generated_by"], "deterministic_rescheduler")
        self.assertEqual(res["original_plan"], snapshot)
        self.assertEqual(original, snapshot)  # input never mutated
        self.assertEqual(len(res["plan"]), 5)
        self.assertEqual(res["summary"]["remaining_weeks"], 5)

        kept_skills = _collect_all_skills(res["plan"])
        for hg in self.HIGH_GAPS:
            self.assertIn(hg.lower(), kept_skills)
        self.assertGreater(len(res["changes"]), 0)
        self.assertIn("Kafka", res["dropped_skills"])

    def test_reschedule_2_weeks_lost_keeps_all_high_priority_gaps(self):
        original = _sample_six_week_plan()
        res = reschedule_roadmap(
            original,
            weeks_lost=2,
            available_hours_per_week=10,
            high_priority_skills=self.HIGH_GAPS,
        )

        self.assertEqual(len(res["plan"]), 4)
        self.assertEqual(res["summary"]["remaining_weeks"], 4)
        kept_skills = _collect_all_skills(res["plan"])
        for hg in self.HIGH_GAPS:
            self.assertIn(hg.lower(), kept_skills)

        # Revision items are dropped to compress 5 kept weeks into 4
        total_revisions = sum(len(w.get("revision_tasks") or []) for w in res["plan"])
        self.assertEqual(total_revisions, 0)
        self.assertGreater(res["summary"]["dropped_revision_count"], 0)
        self.assertEqual(len(res["original_plan"]), 6)

    def test_reschedule_3_weeks_lost_merges_weeks_without_dropping_high_priority(self):
        original = _sample_six_week_plan()
        res = reschedule_roadmap(
            original,
            weeks_lost=3,
            available_hours_per_week=8,
            high_priority_skills=self.HIGH_GAPS,
        )

        self.assertEqual(len(res["plan"]), 3)
        self.assertEqual(res["summary"]["remaining_weeks"], 3)
        self.assertEqual(res["summary"]["available_hours_per_week"], 8)
        kept_skills = _collect_all_skills(res["plan"])
        for hg in self.HIGH_GAPS:
            self.assertIn(hg.lower(), kept_skills)
        self.assertGreaterEqual(res["summary"]["merged_weeks_count"], 1)
        self.assertTrue(any(c["type"] == "merged_weeks" for c in res["changes"]))
        self.assertTrue(any(c["type"] == "compressed_timeline" for c in res["changes"]))

    def test_zero_hours_edge_case_pauses_cleanly_and_retains_high_priority(self):
        original = _sample_six_week_plan()
        res = reschedule_roadmap(
            original,
            weeks_lost=1,
            available_hours_per_week=0,
            high_priority_skills=self.HIGH_GAPS,
        )

        self.assertTrue(res["success"])
        self.assertTrue(res["summary"]["is_paused"])
        self.assertEqual(res["summary"]["available_hours_per_week"], 0)
        for wk in res["plan"]:
            self.assertEqual(wk["estimated_hours"], 0)
            self.assertTrue(wk["is_paused"])
            self.assertEqual(wk["revision_tasks"], [])

        kept_skills = _collect_all_skills(res["plan"])
        for hg in self.HIGH_GAPS:
            self.assertIn(hg.lower(), kept_skills)
        self.assertEqual(len(res["preserved_high_priority_skills"]), 3)
        self.assertTrue(any(c["type"] == "paused" for c in res["changes"]))
        self.assertEqual(len(res["original_plan"]), 6)

    def test_runs_deterministically_with_zero_ai_or_network_calls(self):
        original = _sample_six_week_plan()
        with patch("urllib.request.urlopen", side_effect=AssertionError("No network/AI calls allowed")):
            r1 = reschedule_roadmap(original, weeks_lost=2, available_hours_per_week=6, high_priority_skills=self.HIGH_GAPS)
            r2 = reschedule_roadmap(original, weeks_lost=2, available_hours_per_week=6, high_priority_skills=self.HIGH_GAPS)
        self.assertEqual(r1["plan"], r2["plan"])
        self.assertEqual(r1["changes"], r2["changes"])

    def test_extract_skill_priorities_from_analysis_results(self):
        results = {
            "skill_gap": [
                {"skill": "System Design", "priority": "High"},
                {"skill": "Docker", "importance": "High"},
                {"skill": "Kafka", "importance": "Low"},
            ],
            "job_match": {"missing_skills": ["System Design", "Docker", "GraphQL"]},
        }
        high, pmap = extract_skill_priorities(results)
        self.assertIn("System Design", high)
        self.assertIn("Docker", high)
        self.assertEqual(pmap["kafka"], "Low")


class TestRoadmapBehindUiAndRouteWiring(unittest.TestCase):
    def test_dashboard_template_and_js_have_im_behind_controls(self):
        html = (REPO_ROOT / "templates/dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="btnImBehindRoadmap"', html)
        self.assertIn("I'm behind", html)
        self.assertIn('id="behindWeeksLostInput"', html)
        self.assertIn('id="behindAvailableHoursInput"', html)
        self.assertIn('id="roadmapRescheduleSummaryBox"', html)
        self.assertIn('id="btnToggleOriginalRoadmap"', html)
        self.assertIn('id="originalRoadmapTimelineContainer"', html)

        js = (REPO_ROOT / "static/js/modules/dashboard.js").read_text(encoding="utf-8")
        self.assertIn("initRoadmapRescheduler", js)
        self.assertIn("/roadmap/reschedule", js)

    def test_reschedule_route_exists_without_calling_ai(self):
        routes_src = (REPO_ROOT / "routes/analysis.py").read_text(encoding="utf-8")
        idx = routes_src.index("def api_reschedule_analysis_roadmap")
        fn_block = routes_src[idx : idx + 2800]
        self.assertIn('/api/analysis/<analysis_id>/roadmap/reschedule', routes_src)
        self.assertIn("reschedule_roadmap", fn_block)
        self.assertNotIn("gemini", fn_block.lower())


@unittest.skipUnless(HAS_FLASK, "Flask application dependencies not installed")
class TestRoadmapRescheduleRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
        cls.client = cls.app.test_client()

    def test_reschedule_endpoint_rejects_negative_inputs(self):
        resp = self.client.post(
            "/api/analysis/nonexistent-id/roadmap/reschedule",
            json={"weeks_lost": -1},
        )
        self.assertIn(resp.status_code, (400, 404))


if __name__ == "__main__":
    unittest.main()
