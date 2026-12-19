"""Tests for Issue #2223: Personal Student Invite Link, Self-Referral Guard & Account Deletion."""

import importlib.util
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from utils.student_referral_invite_service import (
    get_or_create_student_invite_code,
    get_student_invite_summary,
    purge_student_referral_data,
    record_referral_signup,
    resolve_referrer_by_invite_code,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None


def _make_temp_conn_ctx(db_file: Path):
    @contextmanager
    def _temp_conn():
        conn = sqlite3.connect(str(db_file))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    return _temp_conn


class TestStudentInviteLink2223(unittest.TestCase):
    def test_stable_invite_code_and_zero_pii_summary(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "invite_stable.db"
            conn_ctx = _make_temp_conn_ctx(db_file)
            with patch("utils.student_referral_invite_service.get_db_connection", side_effect=conn_ctx):
                c1 = get_or_create_student_invite_code("stu_alpha")
                c2 = get_or_create_student_invite_code("stu_alpha")
                c_other = get_or_create_student_invite_code("stu_beta")

                self.assertEqual(c1, c2)
                self.assertNotEqual(c1, c_other)
                self.assertEqual(resolve_referrer_by_invite_code(c1), "stu_alpha")

                summary = get_student_invite_summary("stu_alpha", base_url="https://campus.example.edu")
                self.assertEqual(set(summary.keys()), {"invite_code", "invite_url", "signup_count"})
                self.assertEqual(summary["invite_url"], f"https://campus.example.edu/register?ref={c1}")
                self.assertEqual(summary["signup_count"], 0)

    def test_signups_increment_once_block_self_referrals_and_purge_on_delete(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "invite_flow.db"
            conn_ctx = _make_temp_conn_ctx(db_file)
            with conn_ctx() as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT, email TEXT UNIQUE)"
                )
                conn.execute(
                    "INSERT INTO users (id, name, email) VALUES ('stu_ref', 'Alice', 'alice@college.edu')"
                )
                conn.commit()

            with patch("utils.student_referral_invite_service.get_db_connection", side_effect=conn_ctx):
                code = get_or_create_student_invite_code("stu_ref")

                # 1. Self-referrals rejected (same id, matching session id, or matching email)
                self.assertEqual(
                    record_referral_signup(code, "stu_ref")["reason"],
                    "self_referral",
                )
                self.assertEqual(
                    record_referral_signup(code, "stu_alt", active_session_student_id="stu_ref")["reason"],
                    "self_referral",
                )
                self.assertEqual(
                    record_referral_signup(code, "stu_alt", new_email="ALICE@college.edu")["reason"],
                    "self_referral",
                )
                self.assertEqual(get_student_invite_summary("stu_ref")["signup_count"], 0)

                # 2. Invalid invite code ignored cleanly
                self.assertEqual(record_referral_signup("ref_invalid_999", "stu_friend_1")["reason"], "invalid_code")

                # 3. Valid new classmate signup increments count once
                ok1 = record_referral_signup(code, "stu_friend_1", new_email="bob@college.edu")
                self.assertTrue(ok1["recorded"])
                dup1 = record_referral_signup(code, "stu_friend_1", new_email="bob@college.edu")
                self.assertFalse(dup1["recorded"])
                self.assertEqual(dup1["reason"], "already_counted")

                ok2 = record_referral_signup(code, "stu_friend_2", new_email="carol@college.edu")
                self.assertTrue(ok2["recorded"])

                summary = get_student_invite_summary("stu_ref")
                self.assertEqual(summary["signup_count"], 2)

                # 4. Invitee account deletion decrements/removes that invitee record
                purge_student_referral_data("stu_friend_2")
                self.assertEqual(get_student_invite_summary("stu_ref")["signup_count"], 1)

                # 5. Referrer account deletion purges invite code & remaining counts
                removed = purge_student_referral_data("stu_ref")
                self.assertEqual(removed, 2)
                self.assertIsNone(resolve_referrer_by_invite_code(code))

    def test_profile_register_templates_and_db_delete_cascade_wiring(self):
        profile_html = (REPO_ROOT / "templates" / "profile.html").read_text(encoding="utf-8")
        self.assertIn('id="studentInviteCard"', profile_html)
        self.assertIn('id="studentInviteUrlInput"', profile_html)
        self.assertIn('id="studentInviteSignupCount"', profile_html)
        self.assertIn("no personal details of invited classmates", profile_html)

        reg_html = (REPO_ROOT / "templates" / "register.html").read_text(encoding="utf-8")
        self.assertIn('name="ref"', reg_html)

        users_py = (REPO_ROOT / "db" / "users.py").read_text(encoding="utf-8")
        self.assertIn("student_referral_codes", users_py)
        self.assertIn("student_referral_signups", users_py)

        auth_py = (REPO_ROOT / "routes" / "auth.py").read_text(encoding="utf-8")
        self.assertIn("/api/profile/invite-link", auth_py)
        self.assertIn("record_referral_signup", auth_py)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP profile endpoint tests")
    def test_profile_invite_link_api_requires_auth_and_hides_pii(self):
        from app import create_app

        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "flask_invite.db"
            conn_ctx = _make_temp_conn_ctx(db_file)
            app = create_app()
            app.config["TESTING"] = True
            client = app.test_client()

            with patch("utils.student_referral_invite_service.get_db_connection", side_effect=conn_ctx):
                self.assertEqual(client.get("/api/profile/invite-link").status_code, 401)
                with client.session_transaction() as sess:
                    sess["user_id"] = "flask_stu_2223"
                res = client.get("/api/profile/invite-link")
                self.assertEqual(res.status_code, 200)
                payload = res.get_json()
                self.assertTrue(payload["success"])
                self.assertIn("/register?ref=", payload["invite_url"])
                self.assertEqual(payload["signup_count"], 0)


if __name__ == "__main__":
    unittest.main()
