"""
Tests for Issue #2327: Spaced Refresh Schedule for Roadmap Skills.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
import tempfile
import types
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

# Minimal stubs ONLY when running under stripped system Python without python-dotenv / Flask
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.__spec__ = importlib.machinery.ModuleSpec("dotenv", None)
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None
if not _HAS_FLASK and "flask" not in sys.modules:
    _flask_stub = types.ModuleType("flask")
    _flask_stub.__spec__ = importlib.machinery.ModuleSpec("flask", None)
    _flask_stub.has_request_context = lambda: False
    _flask_stub.has_app_context = lambda: False
    _flask_stub.session = {}
    _flask_stub.g = types.SimpleNamespace()
    _flask_stub.request = types.SimpleNamespace(headers={}, args={}, path="/", remote_addr="127.0.0.1")
    _flask_stub.jsonify = lambda *a, **kw: (a[0] if a else kw)
    _flask_stub.flash = lambda *a, **kw: None
    _flask_stub.redirect = lambda loc, *a, **kw: loc
    _flask_stub.url_for = lambda ep, *a, **kw: f"/{ep}"
    _flask_stub.make_response = lambda body="", *a, **kw: body
    _flask_stub.render_template = lambda tpl, *a, **kw: tpl
    _flask_stub.current_app = types.SimpleNamespace(config={})
    sys.modules["flask"] = _flask_stub

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import config  # noqa: E402
from db.migrations import run_migrations  # noqa: E402
from db.users import (  # noqa: E402
    create_user,
    delete_user_account_and_personal_data,
    get_email_notification_preferences,
    update_email_notification_preferences,
)
from utils.email_service import EmailNotificationService  # noqa: E402
from utils.roadmap_skill_refresh_service import (  # noqa: E402
    SPACED_INTERVAL_DAYS,
    SkillRefreshValidationError,
    attach_skill_refresh_to_roadmap,
    compute_next_schedule,
    dispatch_skill_refresh_reminders,
    evaluate_skill_refresh_state,
    get_today_refresh_proposal,
    list_student_skill_practices,
    record_skill_practice,
)
from utils.sri_validator import scan_template_content  # noqa: E402
from utils.web_push_service import (  # noqa: E402
    build_safe_push_payload,
    register_push_subscription,
    update_push_preferences,
)


class TestSpacedScheduleMath(unittest.TestCase):
    def test_first_practice_interval_by_confidence(self) -> None:
        d = date(2026, 5, 1)
        self.assertEqual(SPACED_INTERVAL_DAYS, (1, 3, 7, 14))

        s_low = compute_next_schedule(confidence_rating=2, practised_date=d)
        self.assertEqual(s_low["interval_days"], 1)
        self.assertEqual(s_low["next_review_date"], "2026-05-02")

        s_mid = compute_next_schedule(confidence_rating=3, practised_date=d)
        self.assertEqual(s_mid["interval_days"], 1)
        self.assertEqual(s_mid["next_review_date"], "2026-05-02")

        s_good = compute_next_schedule(confidence_rating=4, practised_date=d)
        self.assertEqual(s_good["interval_days"], 3)
        self.assertEqual(s_good["next_review_date"], "2026-05-04")

        s_strong = compute_next_schedule(confidence_rating=5, practised_date=d)
        self.assertEqual(s_strong["interval_days"], 7)
        self.assertEqual(s_strong["next_review_date"], "2026-05-08")

    def test_interval_progression_1_3_7_14_and_reset_on_low_confidence(self) -> None:
        # 1d -> 3d -> 7d -> 14d -> 14d
        step0 = compute_next_schedule(confidence_rating=3, practised_date=date(2026, 6, 1))
        self.assertEqual(step0["interval_days"], 1)

        step1 = compute_next_schedule(
            confidence_rating=4,
            practised_date=date(2026, 6, 2),
            previous_interval_index=step0["interval_index"],
            previous_interval_days=step0["interval_days"],
            previous_next_review_date=date(2026, 6, 2),
        )
        self.assertEqual(step1["interval_days"], 3)

        step2 = compute_next_schedule(
            confidence_rating=4,
            practised_date=date(2026, 6, 5),
            previous_interval_index=step1["interval_index"],
            previous_interval_days=step1["interval_days"],
            previous_next_review_date=date(2026, 6, 5),
        )
        self.assertEqual(step2["interval_days"], 7)

        step3 = compute_next_schedule(
            confidence_rating=5,
            practised_date=date(2026, 6, 12),
            previous_interval_index=step2["interval_index"],
            previous_interval_days=step2["interval_days"],
            previous_next_review_date=date(2026, 6, 12),
        )
        self.assertEqual(step3["interval_days"], 14)

        # Capped at max interval (14d)
        step4 = compute_next_schedule(
            confidence_rating=5,
            practised_date=date(2026, 6, 26),
            previous_interval_index=step3["interval_index"],
            previous_interval_days=step3["interval_days"],
            previous_next_review_date=date(2026, 6, 26),
        )
        self.assertEqual(step4["interval_days"], 14)

        # Low confidence drops straight back to 1 day
        reset = compute_next_schedule(
            confidence_rating=2,
            practised_date=date(2026, 7, 10),
            previous_interval_index=step4["interval_index"],
            previous_interval_days=step4["interval_days"],
            previous_next_review_date=date(2026, 7, 10),
        )
        self.assertEqual(reset["interval_index"], 0)
        self.assertEqual(reset["interval_days"], 1)

    def test_missed_days_step_back_and_leap_year_year_end_dates(self) -> None:
        # Moderate confidence after missing >= previous interval steps back 1 level (7 -> 3)
        stepped_back = compute_next_schedule(
            confidence_rating=3,
            practised_date=date(2026, 6, 25),
            previous_interval_index=2,
            previous_interval_days=7,
            previous_next_review_date=date(2026, 6, 12),  # missed by 13 days (>= 7)
        )
        self.assertEqual(stepped_back["interval_days"], 3)
        self.assertEqual(stepped_back["prior_days_overdue"], 13)
        self.assertEqual(stepped_back["next_review_date"], "2026-06-28")

        # Leap year Feb 28 + 1 -> Feb 29
        leap = compute_next_schedule(confidence_rating=2, practised_date=date(2024, 2, 28))
        self.assertEqual(leap["next_review_date"], "2024-02-29")

        # Year rollover Dec 30 + 3 -> Jan 2
        rollover = compute_next_schedule(confidence_rating=4, practised_date=date(2026, 12, 30))
        self.assertEqual(rollover["next_review_date"], "2027-01-02")

        # Future last_practised_date edge case clamps days_since_practised and marks not due
        future_eval = evaluate_skill_refresh_state(
            skill_name="Graphs",
            last_practised_date="2026-08-10",
            confidence_rating=4,
            next_review_date="2026-08-13",
            interval_days=3,
            reference_date="2026-08-05",
        )
        self.assertEqual(future_eval["days_since_practised"], 0)
        self.assertFalse(future_eval["is_due"])
        self.assertEqual(future_eval["status"], "fresh")
        self.assertEqual(future_eval["due_in_days"], 8)


class TestRoadmapSkillPersistenceAndOptInReminders(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "skill_refresh_2327.db"
        self._db_patch = mock.patch.object(config, "DATABASE_PATH", str(self.db_path))
        self._cfg_patch = mock.patch.object(config.Config, "DATABASE_PATH", str(self.db_path))
        self._db_patch.start()
        self._cfg_patch.start()
        run_migrations(str(self.db_path))

    def tearDown(self) -> None:
        self._cfg_patch.stop()
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def test_store_practice_propose_today_and_attach_roadmap(self) -> None:
        sid = "stu_refresh_1"

        # Validation guards
        with self.assertRaises(SkillRefreshValidationError):
            record_skill_practice(student_id=sid, skill_name="", confidence_rating=3)
        with self.assertRaises(SkillRefreshValidationError):
            record_skill_practice(student_id=sid, skill_name="Docker", confidence_rating=6)
        with self.assertRaises(SkillRefreshValidationError):
            record_skill_practice(student_id=sid, skill_name="Docker", confidence_rating=True)
        with self.assertRaises(SkillRefreshValidationError):
            record_skill_practice(
                student_id=sid,
                skill_name="Docker",
                confidence_rating=3,
                practised_date="not-a-date",
            )

        # Skill A: practised 10 days ago with conf 2 (1d interval -> 9 days overdue!)
        record_skill_practice(
            student_id=sid,
            skill_name="Dynamic Programming",
            confidence_rating=2,
            practised_date="2026-06-01",
            notes="Struggled with state transitions",
        )
        # Skill B: practised 3 days ago with conf 4 (3d interval -> due exact today 2026-06-11? Practised 2026-06-08)
        record_skill_practice(
            student_id=sid,
            skill_name="  PostgreSQL ",
            confidence_rating=4,
            practised_date="2026-06-08",
        )
        # Canonical key upsert overwrites whitespace/case variant cleanly
        record_skill_practice(
            student_id=sid,
            skill_name="postgresql",
            confidence_rating=4,
            practised_date="2026-06-08",
        )
        # Skill C: practised 1 day ago with conf 5 (7d interval -> fresh on 2026-06-11)
        record_skill_practice(
            student_id=sid,
            skill_name="Docker",
            confidence_rating=5,
            practised_date="2026-06-10",
        )

        # Wait: skill B was practised twice on 2026-06-08 (step 1=3d -> step 2=7d),
        # so re-test an exact due-today skill with a single record:
        record_skill_practice(
            student_id=sid,
            skill_name="System Design",
            confidence_rating=4,
            practised_date="2026-06-08",  # next review = 2026-06-11
        )

        all_rows = list_student_skill_practices(sid, reference_date="2026-06-11")
        self.assertEqual(len(all_rows), 4)

        proposal = get_today_refresh_proposal(
            sid,
            roadmap_skills=["Dynamic Programming", "System Design", "Docker", "Kubernetes"],
            reference_date="2026-06-11",
        )
        due_names = [item["skill_name"] for item in proposal["due_today"]]
        self.assertEqual(due_names, ["Dynamic Programming", "System Design"])
        self.assertEqual(proposal["due_today"][0]["missed_days"], 9)
        self.assertEqual(proposal["due_today"][0]["status"], "overdue")
        self.assertEqual(proposal["due_today"][1]["missed_days"], 0)
        self.assertEqual(proposal["due_today"][1]["status"], "due_today")
        self.assertEqual(proposal["overdue_count"], 1)
        self.assertEqual(proposal["due_today_count"], 1)
        self.assertEqual(proposal["unpractised_skills"], ["Kubernetes"])

        plan = [
            {
                "week": "Week 1",
                "skills": ["Dynamic Programming", "Docker", "Kubernetes"],
                "skill_statuses": [
                    {"skill": "Dynamic Programming", "status": "in_progress", "max_progress_pct": 50}
                ],
            }
        ]
        attach_skill_refresh_to_roadmap(plan, student_id=sid, reference_date="2026-06-11")
        statuses = {s["skill"]: s for s in plan[0]["skill_statuses"]}
        # Course progress metadata preserved while refresh metadata is attached
        self.assertEqual(statuses["Dynamic Programming"]["status"], "in_progress")
        self.assertEqual(statuses["Dynamic Programming"]["last_practised_date"], "2026-06-01")
        self.assertEqual(statuses["Dynamic Programming"]["confidence_rating"], 2)
        self.assertEqual(statuses["Dynamic Programming"]["missed_days"], 9)
        self.assertTrue(statuses["Dynamic Programming"]["is_due"])
        self.assertFalse(statuses["Docker"]["is_due"])
        self.assertEqual(statuses["Kubernetes"]["refresh_status"], "unpractised")

    def test_reminders_only_dispatch_on_existing_channels_when_opted_in(self) -> None:
        create_user("stu_opt_1", "Asha Verma", "asha@example.com", "pw_hash")
        create_user("stu_noopt_2", "Rohan Nair", "rohan@example.com", "pw_hash")

        record_skill_practice(
            student_id="stu_opt_1",
            skill_name="Graphs & <script>alert(1)</script>",
            confidence_rating=2,
            practised_date="2026-06-01",
        )
        record_skill_practice(
            student_id="stu_noopt_2",
            skill_name="System Design",
            confidence_rating=1,
            practised_date="2026-06-01",
        )

        # Default preference MUST NOT opt the user into skill refresh reminders
        self.assertFalse(get_email_notification_preferences("stu_noopt_2")["notify_skill_refresh"])
        self.assertFalse(get_email_notification_preferences("stu_opt_1")["notify_skill_refresh"])

        sent_emails = []
        sent_pushes = []

        class _MockEmailService(EmailNotificationService):
            def send_email(self, recipient_email, subject, html_content, plain_text=None):
                sent_emails.append(
                    {
                        "to": recipient_email,
                        "subject": subject,
                        "html": html_content,
                        "plain": plain_text,
                    }
                )
                return True

        def _mock_push_sender(**kwargs):
            sent_pushes.append(kwargs)

        # 1. Nobody opted in -> 0 emails, 0 push notifications
        res_none = dispatch_skill_refresh_reminders(
            reference_date="2026-06-11",
            email_service=_MockEmailService(),
            push_sender=_mock_push_sender,
        )
        self.assertEqual(res_none["sent_email_count"], 0)
        self.assertEqual(res_none["sent_push_count"], 0)
        self.assertEqual(res_none["skipped_not_opted_in"], 2)
        self.assertEqual(sent_emails, [])
        self.assertEqual(sent_pushes, [])

        # 2. Opt stu_opt_1 into skill refresh via existing email + web push channels
        update_email_notification_preferences(
            student_id="stu_opt_1",
            email="asha@example.com",
            email_enabled=True,
            notify_skill_refresh=True,
        )
        with mock.patch("utils.web_push_service.get_vapid_config", return_value={"configured": True, "public_key": "k", "private_key": "p", "subject": "mailto:test@example.com"}):
            register_push_subscription(
                "stu_opt_1",
                {
                    "endpoint": "https://push.example.com/sub/stu_opt_1",
                    "keys": {"p256dh": "pub", "auth": "auth"},
                },
            )
            update_push_preferences("stu_opt_1", push_enabled=True, quiet_hours_enabled=False)

            res_opt = dispatch_skill_refresh_reminders(
                reference_date="2026-06-11",
                email_service=_MockEmailService(),
                push_sender=_mock_push_sender,
            )

        self.assertEqual(res_opt["sent_email_count"], 1)
        self.assertEqual(res_opt["sent_push_count"], 1)
        self.assertEqual(res_opt["skipped_not_opted_in"], 1)  # stu_noopt_2 skipped
        self.assertEqual(len(sent_emails), 1)
        self.assertEqual(sent_emails[0]["to"], "asha@example.com")
        self.assertNotIn("<script>", sent_emails[0]["html"])
        self.assertIn("&lt;script&gt;", sent_emails[0]["html"])
        self.assertEqual(len(sent_pushes), 1)
        self.assertIn("Roadmap Skill Refresh Due", sent_pushes[0]["data"])

        # 3. Same-day duplicate dispatch is skipped
        with mock.patch("utils.web_push_service.get_vapid_config", return_value={"configured": True, "public_key": "k", "private_key": "p", "subject": "mailto:test@example.com"}):
            res_dup = dispatch_skill_refresh_reminders(
                reference_date="2026-06-11",
                email_service=_MockEmailService(),
                push_sender=_mock_push_sender,
            )
        self.assertEqual(res_dup["sent_email_count"], 0)
        self.assertEqual(res_dup["sent_push_count"], 0)
        self.assertEqual(res_dup["skipped_already_reminded"], 1)

        # 4. Safe push payload builder for skill_refresh_reminder contains no PII
        payload = build_safe_push_payload(event_type="skill_refresh_reminder", days_remaining=3)
        self.assertEqual(payload["title"], "Roadmap Skill Refresh Due")
        self.assertIn("3 roadmap skills", payload["body"])

    def test_account_deletion_removes_skill_practice_records(self) -> None:
        sid = "stu_del_refresh"
        create_user(sid, "Delete Me", "del@example.com", "pw_hash")
        record_skill_practice(
            student_id=sid,
            skill_name="SQL Joins",
            confidence_rating=4,
            practised_date="2026-06-05",
        )
        self.assertEqual(len(list_student_skill_practices(sid)), 1)
        delete_user_account_and_personal_data(sid)
        self.assertEqual(len(list_student_skill_practices(sid)), 0)


class TestTemplatesAndStaticAssets(unittest.TestCase):
    def test_dashboard_and_notification_settings_sri_and_elements(self) -> None:
        for rel in ("templates/dashboard.html", "templates/notification_settings.html"):
            path = REPO_ROOT / rel
            content = path.read_text(encoding="utf-8")
            issues = scan_template_content(content, path.name)
            self.assertEqual(issues, [], f"SRI issues in {rel}: {issues}")

        dash = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("roadmapSkillRefreshCard", dash)
        self.assertIn("roadmap_skill_refresh.js", dash)
        self.assertIn("roadmapRefreshDueList", dash)

        notif = (REPO_ROOT / "templates" / "notification_settings.html").read_text(encoding="utf-8")
        self.assertIn("notify_skill_refresh", notif)

        js = (REPO_ROOT / "static" / "js" / "roadmap_skill_refresh.js").read_text(encoding="utf-8")
        self.assertIn("/api/roadmap/skills/practice", js)
        self.assertNotIn("innerHTML +=", js)


@unittest.skipUnless(_HAS_FLASK, "Flask is not installed in system Python")
class TestRoadmapSkillRefreshRoutes(unittest.TestCase):
    def setUp(self) -> None:
        from app import create_app

        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "skill_refresh_routes.db"
        self._db_patch = mock.patch.object(config, "DATABASE_PATH", str(self.db_path))
        self._cfg_patch = mock.patch.object(config.Config, "DATABASE_PATH", str(self.db_path))
        self._db_patch.start()
        self._cfg_patch.start()
        run_migrations(str(self.db_path))
        self.app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._cfg_patch.stop()
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def test_practice_and_refresh_api_endpoints(self) -> None:
        with self.client.session_transaction() as sess:
            sess["student_id"] = "stu_route_refresh"
            sess["user_id"] = "stu_route_refresh"
            sess["user_role"] = "student"

        post_resp = self.client.post(
            "/api/roadmap/skills/practice",
            json={
                "skill_name": "System Design",
                "confidence_rating": 2,
                "practised_date": "2026-06-01",
            },
        )
        self.assertEqual(post_resp.status_code, 200)
        data = post_resp.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["skill"]["next_review_date"], "2026-06-02")

        get_resp = self.client.get(
            "/api/roadmap/skills/refresh?skills=System+Design,Docker&reference_date=2026-06-05"
        )
        self.assertEqual(get_resp.status_code, 200)
        proposal = get_resp.get_json()
        self.assertEqual(proposal["total_due"], 1)
        self.assertEqual(proposal["due_today"][0]["missed_days"], 3)
        self.assertEqual(proposal["unpractised_skills"], ["Docker"])


if __name__ == "__main__":
    unittest.main()
