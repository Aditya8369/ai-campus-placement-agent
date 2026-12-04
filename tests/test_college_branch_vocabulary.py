"""
Tests for College & Branch Autocomplete with Controlled Vocabulary (#1149)
==========================================================================
Covers:
1. Schema & consistency validation of `data/branches.json` and `data/colleges.json`.
2. Alias-based autocomplete suggestions (e.g., 'CSE', 'C.S.E.', 'Computer Science', 'IITB').
3. Normalization of stored profile values and eligibility engine compatibility.
4. Extensible college vocabulary via `EXTRA_COLLEGES_PATH`.
5. 'Other' entry submission, maintainer moderation queue, and backfill into profiles.
6. CLI migration script (`scripts/normalize_vocabulary.py`) `--dry-run` and `--apply`.
7. Profile autocomplete UI, `/api/vocabulary/*` endpoints, and `/admin/vocabulary` moderation.
"""

import json
import sqlite3
from pathlib import Path

import pytest

import config
from db.coding_practice import save_student_profile
from db.migrations import run_migrations
from scripts.normalize_vocabulary import main as normalize_cli_main
from utils.eligibility_engine import validate_student_academics
from utils.vocabulary_service import (
    DEFAULT_BRANCHES_PATH,
    DEFAULT_BRANCHES_SCHEMA_PATH,
    DEFAULT_COLLEGES_PATH,
    DEFAULT_COLLEGES_SCHEMA_PATH,
    list_vocabulary_submissions,
    moderate_vocabulary_submission,
    normalize_branch,
    normalize_college,
    normalize_existing_profiles,
    submit_vocabulary_moderation,
    suggest_branches,
    suggest_colleges,
    validate_branches_data,
    validate_colleges_data,
    validate_vocabulary_files,
)


@pytest.fixture
def isolated_vocab_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "vocab_test.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_file)
    run_migrations(db_file)
    return db_file


@pytest.fixture
def client(isolated_vocab_db):
    from app import app

    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


class TestVocabularySchemasAndSuggestions:
    """Validates schema files, normalization rules, and extensible suggestions."""

    def test_repository_vocabulary_files_pass_schema_validation(self):
        ok, errors = validate_vocabulary_files(
            branches_path=DEFAULT_BRANCHES_PATH,
            branches_schema_path=DEFAULT_BRANCHES_SCHEMA_PATH,
            colleges_path=DEFAULT_COLLEGES_PATH,
            colleges_schema_path=DEFAULT_COLLEGES_SCHEMA_PATH,
        )
        assert ok is True, f"Vocabulary validation errors: {errors}"

    def test_rejects_duplicate_aliases_and_bad_codes(self):
        ok_b, err_b = validate_branches_data({
            "version": "1.0",
            "branches": [
                {"code": "CSE", "canonical": "Computer Science", "aliases": ["CS"]},
                {"code": "bad-code", "canonical": "Info Tech", "aliases": ["CS"]},
            ],
        })
        assert ok_b is False
        assert any("collides" in e or "code" in e for e in err_b)

        ok_c, err_c = validate_colleges_data({
            "version": "1.0",
            "colleges": [
                {"id": "BAD ID", "canonical": "A", "aliases": ["X"]},
            ],
        })
        assert ok_c is False
        assert err_c

    def test_typing_common_alias_suggests_and_normalizes_canonical_branch(self):
        for query in ("CSE", "C.S.E.", "Computer Science", "cs"):
            suggestions = suggest_branches(query)
            assert suggestions, f"Expected suggestions for '{query}'"
            assert suggestions[0]["canonical"] == "Computer Science & Engineering"

            norm = normalize_branch(query)
            assert norm["matched"] is True
            assert norm["canonical"] == "Computer Science & Engineering"
            assert norm["code"] == "CSE"

        # Eligibility engine also accepts canonical name or alias
        validated = validate_student_academics({
            "cgpa": 8.2,
            "tenth_pct": 85,
            "twelfth_pct": 82,
            "backlogs": 0,
            "branch": "Computer Science & Engineering",
        })
        assert validated["branch"] == "CSE"

    def test_college_vocabulary_aliases_and_deployment_extension(self, tmp_path, monkeypatch):
        col_suggestions = suggest_colleges("IITB")
        assert col_suggestions
        assert col_suggestions[0]["canonical"] == "IIT Bombay"

        ext_file = tmp_path / "extra_colleges.json"
        ext_file.write_text(
            json.dumps({
                "colleges": [
                    {
                        "id": "rvce-bengaluru",
                        "canonical": "RV College of Engineering",
                        "aliases": ["RVCE", "R.V.C.E."],
                    }
                ]
            }),
            encoding="utf-8",
        )
        monkeypatch.setattr(config, "EXTRA_COLLEGES_PATH", str(ext_file))
        res = normalize_college("R.V.C.E.")
        assert res["matched"] is True
        assert res["canonical"] == "RV College of Engineering"


class TestProfileNormalizationModerationAndMigration:
    """Tests normalized storage, 'Other' moderation, and dry-run/apply migration script."""

    def test_save_student_profile_normalizes_branch_and_college(self, isolated_vocab_db):
        saved = save_student_profile(
            student_id="stu_vocab_1",
            full_name="Priya Sharma",
            college="iitb",
            department="C.S.E.",
            db_path=isolated_vocab_db,
        )
        assert saved["college"] == "IIT Bombay"
        assert saved["department"] == "Computer Science & Engineering"

    def test_other_submission_and_admin_moderation_updates_profiles(self, isolated_vocab_db):
        save_student_profile(
            student_id="stu_other_1",
            full_name="Rohan",
            college="State Tech Institute",
            department="Robotics & Mechatronics",
            db_path=isolated_vocab_db,
        )
        sub_b = submit_vocabulary_moderation(
            "branch",
            "Robotics & Mechatronics",
            submitted_by="stu_other_1",
            db_path=isolated_vocab_db,
        )
        assert sub_b is not None and sub_b["status"] == "pending"

        # Deduplicates identical pending submission
        sub_b_dup = submit_vocabulary_moderation(
            "branch",
            "robotics & mechatronics",
            submitted_by="stu_other_2",
            db_path=isolated_vocab_db,
        )
        assert sub_b_dup["duplicate"] is True

        pending = list_vocabulary_submissions(status="pending", db_path=isolated_vocab_db)
        assert len(pending) == 1

        mod_res = moderate_vocabulary_submission(
            sub_b["id"],
            action="merge",
            mapped_canonical="Mechanical Engineering",
            reviewed_by="admin_1",
            db_path=isolated_vocab_db,
        )
        assert mod_res["status"] == "merged"
        assert mod_res["mapped_canonical"] == "Mechanical Engineering"
        assert mod_res["profiles_updated"] == 1

        conn = sqlite3.connect(isolated_vocab_db)
        try:
            dept = conn.execute(
                "SELECT department FROM student_profiles WHERE student_id = 'stu_other_1'"
            ).fetchone()[0]
            assert dept == "Mechanical Engineering"
        finally:
            conn.close()

    def test_migration_script_dry_run_and_apply(self, isolated_vocab_db, capsys):
        conn = sqlite3.connect(isolated_vocab_db)
        try:
            conn.execute(
                """
                INSERT INTO student_profiles (student_id, full_name, college, department)
                VALUES
                  ('mig_1', 'A', 'Indian Institute of Technology Bombay', 'C.S.E.'),
                  ('mig_2', 'B', 'VIT', 'Computer Science'),
                  ('mig_3', 'C', 'Unknown Campus X', 'Unknown Dept Y')
                """
            )
            conn.commit()
        finally:
            conn.close()

        # 1. Dry run leaves database untouched while reporting planned updates
        rc_dry = normalize_cli_main(["--dry-run", "--db-path", isolated_vocab_db, "--json"])
        assert rc_dry == 0
        dry_report = json.loads(capsys.readouterr().out)
        assert dry_report["dry_run"] is True
        assert dry_report["updates_planned"] == 4
        assert dry_report["updates_applied"] == 0

        conn = sqlite3.connect(isolated_vocab_db)
        try:
            row_before = conn.execute(
                "SELECT college, department FROM student_profiles WHERE student_id = 'mig_1'"
            ).fetchone()
            assert tuple(row_before) == ("Indian Institute of Technology Bombay", "C.S.E.")
        finally:
            conn.close()

        # 2. Apply mode writes canonical names
        rc_apply = normalize_cli_main(["--apply", "--db-path", isolated_vocab_db, "--json"])
        assert rc_apply == 0
        apply_report = json.loads(capsys.readouterr().out)
        assert apply_report["dry_run"] is False
        assert apply_report["updates_applied"] == 4

        conn = sqlite3.connect(isolated_vocab_db)
        try:
            r1 = conn.execute("SELECT college, department FROM student_profiles WHERE student_id = 'mig_1'").fetchone()
            r2 = conn.execute("SELECT college, department FROM student_profiles WHERE student_id = 'mig_2'").fetchone()
            assert tuple(r1) == ("IIT Bombay", "Computer Science & Engineering")
            assert tuple(r2) == ("VIT Vellore", "Computer Science & Engineering")
        finally:
            conn.close()


class TestVocabularyRoutesAndProfile:
    """Integration tests covering autocomplete APIs, `/profile`, and `/admin/vocabulary`."""

    def test_autocomplete_api_endpoints_return_canonical_matches(self, client):
        res_b = client.get("/api/vocabulary/branches?q=C.S.E.")
        assert res_b.status_code == 200
        data_b = res_b.get_json()
        assert data_b["success"] is True
        assert data_b["suggestions"][0]["canonical"] == "Computer Science & Engineering"
        assert data_b["normalized"]["canonical"] == "Computer Science & Engineering"

        res_c = client.get("/api/vocabulary/colleges?q=IITB")
        assert res_c.status_code == 200
        data_c = res_c.get_json()
        assert data_c["suggestions"][0]["canonical"] == "IIT Bombay"

    def test_profile_post_normalizes_aliases_and_queues_other_moderation(self, client, isolated_vocab_db):
        get_res = client.get("/profile")
        assert get_res.status_code == 200
        html = get_res.get_data(as_text=True)
        assert 'role="combobox"' in html
        assert 'id="profileDepartmentListbox"' in html

        # Submit alias 'C.S.E.' -> stored as 'Computer Science & Engineering'; custom 'Other' college queued
        post_res = client.post(
            "/profile",
            data={
                "full_name": "Ananya",
                "email": "ananya@example.com",
                "college": "Other",
                "other_college": "Custom Engineering College",
                "department": "C.S.E.",
            },
            follow_redirects=False,
        )
        assert post_res.status_code == 302

        conn = sqlite3.connect(isolated_vocab_db)
        try:
            row = conn.execute("SELECT college, department FROM student_profiles LIMIT 1").fetchone()
            assert row[0] == "Custom Engineering College"
            assert row[1] == "Computer Science & Engineering"
        finally:
            conn.close()

        # Admin moderation endpoint
        assert client.get("/api/admin/vocabulary/submissions").status_code == 403
        admin_headers = {"X-Admin-Key": config.ADMIN_SECRET_KEY}
        subs_resp = client.get("/api/admin/vocabulary/submissions?status=pending", headers=admin_headers)
        assert subs_resp.status_code == 200
        subs = subs_resp.get_json()["submissions"]
        assert len(subs) == 1
        assert subs[0]["raw_value"] == "Custom Engineering College"
