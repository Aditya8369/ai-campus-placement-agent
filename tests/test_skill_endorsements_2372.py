"""
Tests for Peer & Teacher Skill Endorsements (#2372).
"""

from pathlib import Path
import tempfile
import unittest

from utils.skill_endorsements_service import (
    SkillEndorsementError,
    VERIFICATION_SOURCE,
    approve_endorsement,
    create_endorsement_invite_link,
    get_endorsement_link_by_token,
    get_student_endorsement_dashboard,
    get_visible_endorsements,
    hide_endorsement,
    remove_endorsement,
    revoke_endorsement_link,
    submit_endorsement_by_token,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

try:
    from jinja2 import Environment

    _HAS_JINJA2 = True
except Exception:
    _HAS_JINJA2 = False

try:
    from app import app

    _HAS_FLASK_APP = True
except Exception as exc:
    _HAS_FLASK_APP = False
    _FLASK_ERR = str(exc)


class TestSkillEndorsementsWorkflow(unittest.TestCase):
    def test_invite_link_once_per_endorser_per_skill_and_revocable(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/endorsements.db"
            link = create_endorsement_invite_link(
                "student-alice",
                ["Python", "PostgreSQL"],
                student_display_name="Alice Verma",
                relationship_hint="Teacher / Professor",
                db_path=db_path,
            )
            token = link["token"]
            resolved = get_endorsement_link_by_token(token, db_path=db_path)
            self.assertEqual(resolved["target_skills"], ["Python", "PostgreSQL"])

            # Endorser without account submits once for Python
            first = submit_endorsement_by_token(
                token,
                skill_name="Python",
                endorser_name="Dr. Meera Nair",
                relationship="Teacher / Professor",
                comment="Led backend REST handlers cleanly in DBMS project.",
                db_path=db_path,
            )
            self.assertEqual(first["status"], "pending")
            self.assertFalse(first["visible_publicly"])
            self.assertTrue(first["separate_from_quiz"])
            self.assertEqual(first["verification_source"], VERIFICATION_SOURCE)

            # Duplicate attempt by same endorser for same skill via same link fails
            with self.assertRaises(SkillEndorsementError) as dup_ctx:
                submit_endorsement_by_token(
                    token,
                    skill_name="Python",
                    endorser_name="  dr. meera   nair ",
                    relationship="Teacher / Professor",
                    comment="Trying to submit twice for the same skill.",
                    db_path=db_path,
                )
            self.assertEqual(dup_ctx.exception.status_code, 409)

            # Same endorser CAN endorse a different skill on the same link once
            second_skill = submit_endorsement_by_token(
                token,
                skill_name="PostgreSQL",
                endorser_name="Dr. Meera Nair",
                relationship="Teacher / Professor",
                comment="Designed clean indexed schemas and foreign keys.",
                db_path=db_path,
            )
            self.assertEqual(second_skill["skill_name"], "PostgreSQL")

            # Another endorser can also endorse Python once on that invite link
            peer = submit_endorsement_by_token(
                token,
                skill_name="Python",
                endorser_name="Rohan Patel",
                relationship="Classmate / Peer",
                comment="Co-built our hackathon API in Python.",
                db_path=db_path,
            )
            self.assertEqual(peer["endorser_name"], "Rohan Patel")

            # Revoking the link prevents viewing or submitting further endorsements
            revoked = revoke_endorsement_link("student-alice", link["id"], db_path=db_path)
            self.assertEqual(revoked["status"], "revoked")
            with self.assertRaises(SkillEndorsementError) as rev_ctx:
                get_endorsement_link_by_token(token, db_path=db_path)
            self.assertEqual(rev_ctx.exception.status_code, 410)

            with self.assertRaises(SkillEndorsementError):
                submit_endorsement_by_token(
                    token,
                    skill_name="PostgreSQL",
                    endorser_name="Another Peer",
                    relationship="Classmate / Peer",
                    comment="Should be rejected after revoke.",
                    db_path=db_path,
                )

    def test_endorser_must_provide_name_and_valid_comment(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/endorsements_validation.db"
            link = create_endorsement_invite_link("student-alice", ["React"], db_path=db_path)

            with self.assertRaises(SkillEndorsementError) as name_ctx:
                submit_endorsement_by_token(
                    link["token"],
                    skill_name="React",
                    endorser_name="   ",
                    relationship="Classmate / Peer",
                    comment="Built accessible components.",
                    db_path=db_path,
                )
            self.assertEqual(name_ctx.exception.status_code, 400)

    def test_approval_hide_and_remove_visibility_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/endorsements_moderation.db"
            link = create_endorsement_invite_link("student-alice", ["Docker"], db_path=db_path)

            submitted = submit_endorsement_by_token(
                link["token"],
                skill_name="Docker",
                endorser_name="Prof. Arvind",
                relationship="Project Mentor",
                comment="Containerized our microservice stack reliably.",
                db_path=db_path,
            )

            # Pending endorsement MUST NOT be visible publicly yet
            self.assertEqual(get_visible_endorsements("student-alice", db_path=db_path), [])
            dash = get_student_endorsement_dashboard("student-alice", db_path=db_path)
            self.assertEqual(len(dash["pending"]), 1)
            self.assertEqual(dash["visible_count"], 0)

            # Approving exposes it with endorser name, relationship, and non-quiz marker
            approved = approve_endorsement("student-alice", submitted["id"], db_path=db_path)
            self.assertEqual(approved["status"], "approved")
            visible = get_visible_endorsements("student-alice", db_path=db_path)
            self.assertEqual(len(visible), 1)
            self.assertEqual(visible[0]["endorser_name"], "Prof. Arvind")
            self.assertEqual(visible[0]["relationship"], "Project Mentor")
            self.assertFalse(visible[0]["is_quiz_verified"])
            self.assertTrue(visible[0]["separate_from_quiz"])

            # Hiding suppresses it from visible profile & resume analysis without deleting
            hidden = hide_endorsement("student-alice", submitted["id"], db_path=db_path)
            self.assertEqual(hidden["status"], "hidden")
            self.assertEqual(get_visible_endorsements("student-alice", db_path=db_path), [])
            dash_after_hide = get_student_endorsement_dashboard("student-alice", db_path=db_path)
            self.assertEqual(len(dash_after_hide["hidden"]), 1)

            # Removing deletes it completely
            removed = remove_endorsement("student-alice", submitted["id"], db_path=db_path)
            self.assertTrue(removed["removed"])
            dash_after_del = get_student_endorsement_dashboard("student-alice", db_path=db_path)
            self.assertEqual(len(dash_after_del["approved"]), 0)
            self.assertEqual(len(dash_after_del["hidden"]), 0)
            self.assertEqual(len(dash_after_del["pending"]), 0)


class TestSkillEndorsementsTemplatesAndRoutes(unittest.TestCase):
    def test_profile_dashboard_and_public_form_separate_endorsements_from_quizzes(self):
        profile_html = (REPO_ROOT / "templates" / "profile.html").read_text(encoding="utf-8")
        self.assertIn("skillEndorsementsSection", profile_html)
        self.assertIn("strictly separate from Quiz-Based Verification", profile_html)
        self.assertIn("skill_endorsements.js", profile_html)

        dashboard_html = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("peerEndorsementsAnalysisSection", dashboard_html)
        self.assertIn("separate from quiz verification", dashboard_html)
        self.assertIn("Endorsed (Non-Quiz)", dashboard_html)

        public_tpl = (REPO_ROOT / "templates" / "endorse_skill.html").read_text(encoding="utf-8")
        self.assertIn("endorserNameInput", public_tpl)
        self.assertIn("endorserRelationshipSelect", public_tpl)
        self.assertIn("No Account Required", public_tpl)
        self.assertIn("separately from quiz-based skill verification", public_tpl)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("from blueprints.skill_endorsements import skill_endorsements_bp", routes_init)
        self.assertIn("app.register_blueprint(skill_endorsements_bp)", routes_init)

    @unittest.skipUnless(_HAS_JINJA2, "jinja2 not installed")
    def test_modified_templates_parse_cleanly_in_jinja2(self):
        env = Environment()
        for rel in (
            "templates/endorse_skill.html",
            "templates/profile.html",
            "templates/dashboard.html",
        ):
            env.parse((REPO_ROOT / rel).read_text(encoding="utf-8"))

    @unittest.skipUnless(
        _HAS_FLASK_APP,
        f"Flask runtime unavailable locally: {_FLASK_ERR if not _HAS_FLASK_APP else ''}",
    )
    def test_public_endorse_routes_work_without_login(self):
        app.config["TESTING"] = True
        link = create_endorsement_invite_link("flask-test-student", ["Flask"])
        with app.test_client() as client:
            page = client.get(link["endorse_path"])
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"Peer &amp; Teacher Endorsement", page.data)

            post = client.post(
                link["endorse_path"],
                json={
                    "skill_name": "Flask",
                    "endorser_name": "Dr. Rao",
                    "relationship": "Teacher / Professor",
                    "comment": "Built clean blueprint architecture.",
                },
            )
            self.assertEqual(post.status_code, 201)


if __name__ == "__main__":
    unittest.main()
