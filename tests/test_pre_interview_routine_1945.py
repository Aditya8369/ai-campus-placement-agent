"""Tests for Issue #1945: 5-minute pre-interview calm routine & day-of checklist."""

import re
import unittest
from pathlib import Path

from utils.pre_interview_routine import (
    MAX_ROUTINE_SECONDS,
    find_medical_claim_terms,
    get_pre_interview_routine_content,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestPreInterviewRoutine(unittest.TestCase):
    def test_routine_completes_within_five_minutes(self):
        routine = get_pre_interview_routine_content()
        self.assertGreater(routine["total_duration_seconds"], 0)
        self.assertLessEqual(routine["total_duration_seconds"], MAX_ROUTINE_SECONDS)
        self.assertLessEqual(routine["total_duration_minutes"], 5.0)

        checklist_minutes = sum(item["minutes"] for item in routine["day_of_checklist"])
        self.assertLessEqual(checklist_minutes, 5)

    def test_breathing_self_talk_posture_and_counselling_present(self):
        routine = get_pre_interview_routine_content()
        phases = [p["short_label"] for p in routine["breathing"]["phases"]]
        self.assertEqual(phases, ["Inhale", "Hold", "Exhale", "Rest"])
        self.assertEqual(routine["breathing"]["default_total_seconds"], 64)

        self.assertGreaterEqual(len(routine["self_talk_prompts"]), 3)
        self.assertGreaterEqual(len(routine["posture_reminders"]), 3)
        self.assertGreaterEqual(len(routine["day_of_checklist"]), 5)

        contacts = routine["counselling_support"]["contacts"]
        self.assertTrue(contacts)
        self.assertTrue(
            any("counselling" in (c.get("name", "") + c.get("role", "")).lower() for c in contacts)
        )

    def test_fallback_when_support_config_missing(self):
        routine = get_pre_interview_routine_content(support_config_path="/nonexistent/campus_contacts.json")
        self.assertTrue(routine["counselling_support"]["contacts"])
        self.assertIn("not a substitute", routine["counselling_support"]["disclaimer"].lower())

    def test_no_medical_claims_in_routine_or_template(self):
        routine = get_pre_interview_routine_content()
        text_fragments = [
            routine["title"],
            routine["subtitle"],
            routine["non_medical_note"],
            routine["counselling_support"]["disclaimer"],
        ]
        for s in routine["steps"]:
            text_fragments.extend([s["title"], s["summary"]])
        for p in routine["self_talk_prompts"]:
            text_fragments.extend([p["title"], p["text"]])
        for r in routine["posture_reminders"]:
            text_fragments.extend([r["label"], r["detail"]])
        for c in routine["day_of_checklist"]:
            text_fragments.append(c["title"])

        combined_text = "\n".join(text_fragments)
        self.assertEqual(find_medical_claim_terms(combined_text), [])
        # Sanity check that the helper detects positive medical claims
        self.assertTrue(find_medical_claim_terms("This breathing app cures anxiety disorder."))

        tpl_src = (REPO_ROOT / "templates" / "pre_interview_routine.html").read_text(encoding="utf-8")
        tpl_prose = re.sub(r"<[^>]+>|\{\{.*?\}\}|\{%.*?%\}", " ", tpl_src, flags=re.DOTALL)
        self.assertEqual(find_medical_claim_terms(tpl_prose), [])

    def test_template_accessibility_timer_controls_and_route_wiring(self):
        tpl_src = (REPO_ROOT / "templates" / "pre_interview_routine.html").read_text(encoding="utf-8")
        js_src = (REPO_ROOT / "static" / "js" / "pre_interview_routine.js").read_text(encoding="utf-8")
        interview_py = (REPO_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        interview_html = (REPO_ROOT / "templates" / "interview.html").read_text(encoding="utf-8")

        # Accessibility attributes & controls
        self.assertIn('id="btnBreathStart"', tpl_src)
        self.assertIn('id="btnBreathPause"', tpl_src)
        self.assertIn('id="btnBreathReset"', tpl_src)
        self.assertIn('aria-live="polite"', tpl_src)
        self.assertIn('role="progressbar"', tpl_src)
        self.assertIn("aria-pressed", tpl_src)
        self.assertIn('for="customCalmCueInput"', tpl_src)
        self.assertIn("Campus Counselling", tpl_src)

        # Pause & Reset JS functions
        self.assertIn("function pauseTimer", js_src)
        self.assertIn("function resetTimer", js_src)
        self.assertIn("clearInterval", js_src)

        # Route & navigation wiring
        self.assertIn('"/interview/calm-routine"', interview_py)
        self.assertIn('"/api/interview/calm-routine"', interview_py)
        self.assertIn('"pre_interview_routine_view"', routes_init)
        self.assertIn("/interview/calm-routine", interview_html)


if __name__ == "__main__":
    unittest.main()
