"""
Tests for Peer Placement Q&A Forum & Moderation Integration (#2222).

Verifies:
1. Questions can be posted with tags (company, round, topic), answered, upvoted,
   and have an accepted answer marked strictly by the asker.
2. Questions can be filtered by tag/round/topic and sorted by newest or most voted.
3. Users can report posts into the moderation queue and cannot vote or report twice.
4. Inputs are sanitized against HTML/XSS/JS URI payloads and length-bounded.
5. HTTP routes enforce signed-in student sessions, admin moderation authorization,
   and account deletion cascade cleanup.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Minimal dotenv/markupsafe stubs only when running in stripped Python environments
try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None

import config  # noqa: E402
from db.migrations import run_migrations  # noqa: E402
from db.users import create_user, delete_user_account_and_personal_data  # noqa: E402
from tests.factories import create_student  # noqa: E402
from utils.input_validator import ValidationError  # noqa: E402
from utils.placement_qa_service import (  # noqa: E402
    MAX_ANSWER_BODY_LEN,
    MAX_QUESTION_BODY_LEN,
    MAX_QUESTION_TITLE_LEN,
    MAX_TAG_LEN,
    DuplicateReportError,
    DuplicateVoteError,
    accept_answer,
    create_answer,
    create_question,
    ensure_placement_qa_schema,
    get_qa_moderation_queue,
    get_question_detail,
    list_questions,
    moderate_qa_post,
    report_post,
    sanitize_qa_text,
    upvote_post,
)
from utils.sri_validator import scan_template_content  # noqa: E402


class TestPlacementQAForumService2222(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "qa_forum_test.db"
        config.DATABASE_PATH = str(self._db_path)
        run_migrations(str(self._db_path))
        ensure_placement_qa_schema()

    def tearDown(self) -> None:
        config.DATABASE_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def test_post_answer_upvote_once_and_asker_only_accept(self) -> None:
        q = create_question(
            author_user_id="stu_asker",
            author_label="Riya",
            title="Does Razorpay OA allow Python standard library?",
            body="Preparing for the upcoming campus drive coding round next week.",
            company_tag="Razorpay",
            round_tag="OA / Coding",
            topic_tag="DSA",
        )
        self.assertEqual(q["upvote_count"], 0)
        self.assertEqual(q["answer_count"], 0)
        self.assertEqual(q["tags"], ["Razorpay", "OA / Coding", "DSA"])

        ans1 = create_answer(
            question_id=q["id"],
            author_user_id="stu_senior",
            author_label="Arjun (Senior)",
            body="Yes, collections, heapq, and itertools work smoothly on their HackerRank OA.",
        )
        ans2 = create_answer(
            question_id=q["id"],
            author_user_id="stu_peer",
            author_label="Neha",
            body="Make sure you handle fast I/O with sys.stdin for tight constraints.",
        )

        # Upvote question once per user
        up_q = upvote_post("question", q["id"], "stu_peer")
        self.assertEqual(up_q["upvote_count"], 1)
        with self.assertRaises(DuplicateVoteError):
            upvote_post("question", q["id"], "stu_peer")

        # Upvote answer once per user; distinct users allowed
        up_a1 = upvote_post("answer", ans1["id"], "stu_asker")
        self.assertEqual(up_a1["upvote_count"], 1)
        up_a2 = upvote_post("answer", ans1["id"], "stu_peer")
        self.assertEqual(up_a2["upvote_count"], 2)
        with self.assertRaises(DuplicateVoteError):
            upvote_post("answer", ans1["id"], "stu_peer")

        # Non-asker cannot mark an accepted answer
        with self.assertRaises(PermissionError):
            accept_answer(q["id"], ans1["id"], acting_user_id="stu_peer")

        # Asker marks accepted answer; accepted answer floats first in thread detail
        acc = accept_answer(q["id"], ans2["id"], acting_user_id="stu_asker")
        self.assertEqual(acc["accepted_answer_id"], ans2["id"])

        detail = get_question_detail(q["id"], current_user_id="stu_peer")
        self.assertIsNotNone(detail)
        self.assertTrue(detail["has_accepted_answer"])
        self.assertEqual(detail["answer_count"], 2)
        self.assertEqual(detail["answers"][0]["id"], ans2["id"])
        self.assertTrue(detail["answers"][0]["is_accepted"])
        self.assertTrue(detail["user_has_voted"])

    def test_filter_by_tag_and_sort_newest_vs_most_voted(self) -> None:
        q_old_top = create_question(
            author_user_id="stu_1",
            author_label="Student A",
            title="Amazon SDE-1 Bar Raiser Leadership Principles?",
            body="Which Amazon leadership principles come up most often in campus rounds?",
            company_tag="Amazon",
            round_tag="HR",
            topic_tag="Behavioral / STAR",
        )
        time.sleep(0.01)
        q_mid_dbms = create_question(
            author_user_id="stu_2",
            author_label="Student B",
            title="TCS Digital DBMS indexing & joins expectation?",
            body="Should I revise B+ Trees and SQL query optimization before Friday?",
            company_tag="TCS",
            round_tag="Technical",
            topic_tag="DBMS",
        )
        time.sleep(0.01)
        q_newest_amz = create_question(
            author_user_id="stu_3",
            author_label="Student C",
            title="Amazon OA Graph & DP medium difficulty distribution?",
            body="Did recent batches get weighted shortest path or tree DP problems?",
            company_tag="Amazon",
            round_tag="OA / Coding",
            topic_tag="DSA",
        )

        # Give q_old_top 2 votes and q_newest_amz 1 vote
        upvote_post("question", q_old_top["id"], "voter_1")
        upvote_post("question", q_old_top["id"], "voter_2")
        upvote_post("question", q_newest_amz["id"], "voter_1")

        # Filter by company tag "Amazon" sorted newest first
        amz_newest = list_questions(tag="Amazon", sort_by="newest")
        self.assertEqual([q["id"] for q in amz_newest], [q_newest_amz["id"], q_old_top["id"]])

        # Filter by tag "Amazon" sorted most voted first
        amz_top = list_questions(tag="Amazon", sort_by="most_voted")
        self.assertEqual([q["id"] for q in amz_top], [q_old_top["id"], q_newest_amz["id"]])

        # Filter by topic tag "DBMS"
        dbms_list = list_questions(tag="DBMS", sort_by="newest")
        self.assertEqual([q["id"] for q in dbms_list], [q_mid_dbms["id"]])

        # Unfiltered sort by most_voted
        all_top = list_questions(sort_by="most_voted")
        self.assertEqual([q["id"] for q in all_top], [q_old_top["id"], q_newest_amz["id"], q_mid_dbms["id"]])

    def test_sanitization_and_length_limits(self) -> None:
        xss_title = 'SQL Interview <script>alert("xss")</script> Question <img src=x onerror=alert(1)>'
        xss_body = (
            'Should we use <b>prepared statements</b> or '
            '<a href="javascript:steal()">unsafe link</a>? onmouseover=hack()'
        )
        q = create_question(
            author_user_id="stu_sec",
            author_label='<script>x</script>Aman',
            title=xss_title,
            body=xss_body,
            company_tag="<b>Infosys</b>",
            round_tag="Technical",
            topic_tag="DBMS",
        )
        self.assertNotIn("<script", q["title"].lower())
        self.assertNotIn("onerror", q["title"].lower())
        self.assertNotIn("<img", q["title"].lower())
        self.assertNotIn("javascript:", q["body"].lower())
        self.assertNotIn("onmouseover=", q["body"].lower())
        self.assertEqual(q["company_tag"], "Infosys")
        self.assertNotIn("<script", q["author_label"].lower())

        # Over-limit title/body/tag/answer rejected with ValidationError
        with self.assertRaises(ValidationError):
            create_question(
                author_user_id="stu_sec",
                author_label="Aman",
                title="A" * (MAX_QUESTION_TITLE_LEN + 1),
                body="Valid detailed placement question body.",
            )
        with self.assertRaises(ValidationError):
            create_question(
                author_user_id="stu_sec",
                author_label="Aman",
                title="Valid question title",
                body="B" * (MAX_QUESTION_BODY_LEN + 1),
            )
        with self.assertRaises(ValidationError):
            create_question(
                author_user_id="stu_sec",
                author_label="Aman",
                title="Valid question title",
                body="Valid detailed placement question body.",
                company_tag="C" * (MAX_TAG_LEN + 1),
            )
        with self.assertRaises(ValidationError):
            create_answer(
                question_id=q["id"],
                author_user_id="stu_sec",
                author_label="Aman",
                body="Z" * (MAX_ANSWER_BODY_LEN + 1),
            )
        with self.assertRaises(ValidationError):
            sanitize_qa_text("<script>alert(1)</script>", field_name="title", min_len=5, max_len=160)

    def test_report_moderation_workflow_and_account_deletion_purge(self) -> None:
        create_student(id="stu_q", name="Question User", email="q@example.invalid")
        create_student(id="stu_r", name="Reporter User", email="r@example.invalid")

        q = create_question(
            author_user_id="stu_q",
            author_label="Student Q",
            title="Questionable offer referral claim?",
            body="Someone claimed guaranteed interview without shortlisting test.",
            company_tag="General",
            round_tag="General",
            topic_tag="General",
        )
        ans = create_answer(
            question_id=q["id"],
            author_user_id="stu_r",
            author_label="Student R",
            body="Ignore paid referral promises; only apply on official campus portal.",
        )

        rep = report_post("question", q["id"], reporter_user_id="stu_r", reason="Potential scam referral mention")
        self.assertTrue(rep["success"])
        self.assertEqual(rep["moderation_url"], "/admin/moderation")

        # Duplicate report by same user prevented
        with self.assertRaises(DuplicateReportError):
            report_post("question", q["id"], reporter_user_id="stu_r", reason="Spam again")

        queue = get_qa_moderation_queue(status_filter="flagged")
        self.assertGreaterEqual(queue["summary"]["flagged"], 1)
        self.assertTrue(any(item["target_id"] == q["id"] for item in queue["items"]))

        # Moderator rejects the reported answer and dismisses report on question
        mod_ans = moderate_qa_post("answer", ans["id"], action="reject", moderator_id="admin_1", reason="Off-topic")
        self.assertEqual(mod_ans["moderation_status"], "rejected")
        mod_q = moderate_qa_post("question", q["id"], action="dismiss_report", moderator_id="admin_1")
        self.assertEqual(mod_q["moderation_status"], "approved")

        # Deleting author account purges Q&A posts cleanly
        purge_result = delete_user_account_and_personal_data("stu_q")
        self.assertGreaterEqual(purge_result["deleted_counts"].get("placement_qa_questions", 0), 1)
        self.assertIsNone(get_question_detail(q["id"]))

    def test_templates_titles_sri_and_moderation_links(self) -> None:
        qa_html = (PROJECT_ROOT / "templates" / "placement_qa.html").read_text(encoding="utf-8")
        mod_html = (PROJECT_ROOT / "templates" / "admin_moderation.html").read_text(encoding="utf-8")

        self.assertIn("Placement Q&amp;A Forum –", qa_html)
        self.assertIn("Content Moderation Queue (Admin) –", mod_html)
        self.assertIn("{{ moderation_url }}", qa_html)
        self.assertIn("/api/admin/moderation/experiences", mod_html)
        self.assertIn("csrf_token", qa_html)
        self.assertEqual(scan_template_content(qa_html, "placement_qa.html"), [])
        self.assertEqual(scan_template_content(mod_html, "admin_moderation.html"), [])


@unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP Q&A endpoint tests")
class TestPlacementQAForumHTTP2222(unittest.TestCase):
    def setUp(self) -> None:
        from app import app
        from db.migrations import init_db

        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "qa_http_test.db"
        config.DATABASE_PATH = str(self._db_path)

        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        app.config["ENFORCE_LOGIN_IN_TESTS"] = True
        app.config["DATABASE_PATH"] = str(self._db_path)
        init_db(str(self._db_path))

        self.app = app
        self.client = app.test_client()

    def tearDown(self) -> None:
        config.DATABASE_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def _login_user(self, user_id: str, name: str, is_admin: bool = False) -> None:
        with self.client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["user_name"] = name
            sess["user_email"] = f"{user_id}@example.invalid"
            sess["is_admin"] = is_admin
            sess["role"] = "admin" if is_admin else "student"
            sess["user"] = {
                "id": user_id,
                "name": name,
                "role": "admin" if is_admin else "student",
            }
            sess["last_activity"] = time.time()

    def test_requires_signed_in_student_and_supports_full_qa_flow(self) -> None:
        # Anonymous blocked
        anon_get = self.client.get("/api/placement-qa")
        self.assertEqual(anon_get.status_code, 401)
        anon_post = self.client.post("/api/placement-qa", json={"title": "Test Title", "body": "Test question details here."})
        self.assertEqual(anon_post.status_code, 401)

        # Signed-in student posts a question
        self._login_user("student_a", "Student A")
        create_resp = self.client.post(
            "/api/placement-qa",
            json={
                "title": "Microsoft System Design LLD preparation?",
                "body": "Are SOLID principles and Parking Lot LLD expected for freshers?",
                "company_tag": "Microsoft",
                "round_tag": "System Design",
                "topic_tag": "OOP",
            },
        )
        self.assertEqual(create_resp.status_code, 201)
        q_id = create_resp.get_json()["question"]["id"]

        # Second student answers, upvotes once (second attempt -> 409), tries accepting (403), and reports
        self._login_user("student_b", "Student B")
        ans_resp = self.client.post(
            f"/api/placement-qa/{q_id}/answers",
            json={"body": "Focus on clean interfaces, factory/strategy patterns, and extensibility."},
        )
        self.assertEqual(ans_resp.status_code, 201)
        a_id = ans_resp.get_json()["answer"]["id"]

        up1 = self.client.post(f"/api/placement-qa/questions/{q_id}/upvote", json={})
        self.assertEqual(up1.status_code, 200)
        up2 = self.client.post(f"/api/placement-qa/questions/{q_id}/upvote", json={})
        self.assertEqual(up2.status_code, 409)

        acc_forbidden = self.client.post(f"/api/placement-qa/{q_id}/answers/{a_id}/accept", json={})
        self.assertEqual(acc_forbidden.status_code, 403)

        rep_resp = self.client.post(
            f"/api/placement-qa/question/{q_id}/report",
            json={"reason": "Needs moderation check"},
        )
        self.assertEqual(rep_resp.status_code, 200)
        self.assertEqual(rep_resp.get_json()["moderation_url"], "/admin/moderation")

        # Asker accepts answer
        self._login_user("student_a", "Student A")
        acc_ok = self.client.post(f"/api/placement-qa/{q_id}/answers/{a_id}/accept", json={})
        self.assertEqual(acc_ok.status_code, 200)

        # Admin reviews in /admin/moderation and /api/admin/moderation/qa
        non_admin = self.client.get("/api/admin/moderation/qa")
        self.assertEqual(non_admin.status_code, 403)

        self._login_user("admin_1", "Moderator", is_admin=True)
        mod_page = self.client.get("/admin/moderation")
        self.assertEqual(mod_page.status_code, 200)
        self.assertIn(b"Microsoft System Design LLD preparation?", mod_page.data)

        qa_page = self.client.get("/placement-qa?tag=Microsoft&sort=most_voted")
        self.assertEqual(qa_page.status_code, 200)
        self.assertIn(b"Accepted Answer", qa_page.data)


if __name__ == "__main__":
    unittest.main()
