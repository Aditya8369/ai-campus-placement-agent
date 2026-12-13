"""
Tests for cascade account deletion removing related interview and application data (Issue #1584).
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.account_cascade_delete import delete_account_and_related_data


def test_account_deletion_removes_all_related_student_records():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT)")
    conn.execute("CREATE TABLE interviews (id TEXT PRIMARY KEY, student_id TEXT)")
    conn.execute("CREATE TABLE job_applications (id TEXT PRIMARY KEY, student_id TEXT)")
    conn.execute("CREATE TABLE analyses (id TEXT PRIMARY KEY, student_id TEXT)")

    conn.execute("INSERT INTO users VALUES ('stu_1', 'a@example.com'), ('stu_2', 'b@example.com')")
    conn.execute("INSERT INTO interviews VALUES ('i1', 'stu_1'), ('i2', 'stu_2')")
    conn.execute("INSERT INTO job_applications VALUES ('j1', 'stu_1'), ('j2', 'stu_1'), ('j3', 'stu_2')")
    conn.execute("INSERT INTO analyses VALUES ('a1', 'stu_1'), ('a2', 'stu_2')")
    conn.commit()

    res = delete_account_and_related_data(conn, "stu_1")
    assert res["success"] is True
    assert res["deleted_counts"]["users"] == 1
    assert res["deleted_counts"]["interviews"] == 1
    assert res["deleted_counts"]["job_applications"] == 2
    assert res["deleted_counts"]["analyses"] == 1

    # Other user's data must remain untouched
    assert conn.execute("SELECT COUNT(*) FROM users WHERE id='stu_2'").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM interviews WHERE student_id='stu_2'").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM job_applications WHERE student_id='stu_2'").fetchone()[0] == 1
    conn.close()
