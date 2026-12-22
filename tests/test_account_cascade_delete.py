"""
Tests for cascade account deletion removing related interview and application data (Issue #1584).
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tests.factories import create_analysis, create_application, create_student
from utils.account_cascade_delete import delete_account_and_related_data


def test_account_deletion_removes_all_related_student_records():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT)")
    conn.execute("CREATE TABLE interviews (id TEXT PRIMARY KEY, student_id TEXT)")
    conn.execute("CREATE TABLE job_applications (id TEXT PRIMARY KEY, student_id TEXT)")
    conn.execute("CREATE TABLE analyses (id TEXT PRIMARY KEY, student_id TEXT)")

    stu1 = create_student(conn=conn, id="stu_1", email="a@example.test")
    stu2 = create_student(conn=conn, id="stu_2", email="b@example.test")
    conn.execute("INSERT INTO interviews VALUES ('i1', ?), ('i2', ?)", (stu1["id"], stu2["id"]))
    create_application(stu1["id"], conn=conn, app_id="j1")
    create_application(stu1["id"], conn=conn, app_id="j2")
    create_application(stu2["id"], conn=conn, app_id="j3")
    create_analysis(stu1["id"], conn=conn, analysis_id="a1")
    create_analysis(stu2["id"], conn=conn, analysis_id="a2")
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
