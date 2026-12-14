import tempfile
from pathlib import Path

import pytest
from flask import Flask

from blueprints.ppt_notes import ppt_notes_bp
from config import Config
from utils.ppt_notes_store import (
    PPTNotesStoreError,
    create_ppt_note,
    delete_ppt_note,
    list_ppt_notes,
    render_ppt_notes_markdown,
    update_ppt_note,
)


@pytest.fixture
def isolated_ppt_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_ppt_notes.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_ppt_app(isolated_ppt_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-ppt-secret"
    test_app.register_blueprint(ppt_notes_bp)
    return test_app


def test_create_search_update_and_delete_ppt_notes(isolated_ppt_db):
    user_id = "user-ppt-1"

    note1 = create_ppt_note(
        user_id=user_id,
        payload={
            "company_name": "Atlassian",
            "target_role": "SDE-1",
            "session_date": "2026-12-02",
            "team_product_focus": "Jira Cloud workflow automation & Confluence AI search.",
            "compensation_bond_details": "No service bond; 6-month internship with PPO track.",
            "tech_stack_mentioned": "Java, Spring Boot, React, TypeScript, AWS",
            "smart_questions": "- How do new grads ship changes safely in multi-tenant Jira services?",
        },
        db_path=isolated_ppt_db,
    )
    assert note1["question_count"] == 1
    assert "Spring Boot" in note1["tech_tags"]

    note2 = create_ppt_note(
        user_id=user_id,
        payload={
            "company_name": "Razorpay",
            "target_role": "Backend Engineer",
            "session_date": "2026-12-03",
            "team_product_focus": "High-throughput UPI payment gateway routing.",
            "compensation_bond_details": "Zero bond; performance bonus paid semi-annually.",
            "tech_stack_mentioned": "Go, Python, PostgreSQL, Redis, Kubernetes",
            "smart_questions": "- How does Razorpay handle idempotency during peak UPI traffic?",
        },
        db_path=isolated_ppt_db,
    )

    # Search across tech stack & product focus
    upi_matches = list_ppt_notes(
        user_id=user_id,
        search_query="UPI",
        db_path=isolated_ppt_db,
    )
    assert len(upi_matches) == 1
    assert upi_matches[0]["company_name"] == "Razorpay"

    # Update structured block
    updated = update_ppt_note(
        user_id=user_id,
        note_id=note1["id"],
        updates={"smart_questions": "- Question 1?\n- Question 2?"},
        db_path=isolated_ppt_db,
    )
    assert updated["question_count"] == 2

    # Export Markdown
    md_output = render_ppt_notes_markdown([updated, note2])
    assert "# Pre-Placement Talk (PPT) & Recruiter Q&A Notebook" in md_output
    assert "## Atlassian — SDE-1" in md_output
    assert "### Team & Product Focus" in md_output
    assert "### Compensation, Stipend & Bond Details" in md_output
    assert "### Tech Stack & Engineering Practices Mentioned" in md_output
    assert "### Smart Questions to Ask the Interviewer" in md_output

    assert delete_ppt_note(user_id=user_id, note_id=note2["id"], db_path=isolated_ppt_db) is True
    assert len(list_ppt_notes(user_id=user_id, db_path=isolated_ppt_db)) == 1


def test_validation_rejects_missing_company_or_all_empty_blocks(isolated_ppt_db):
    with pytest.raises(PPTNotesStoreError, match="Company name is required"):
        create_ppt_note(
            user_id="user-val",
            payload={"company_name": "", "team_product_focus": "Cloud"},
            db_path=isolated_ppt_db,
        )

    with pytest.raises(PPTNotesStoreError, match="at least one structured PPT note block"):
        create_ppt_note(
            user_id="user-val",
            payload={"company_name": "Google"},
            db_path=isolated_ppt_db,
        )


def test_ppt_notes_blueprint_routes(standalone_ppt_app):
    client = standalone_ppt_app.test_client()

    page = client.get("/ppt-notes")
    assert page.status_code == 200
    assert "Pre-Placement Talk (PPT) & Recruiter Q&A Note-Taker" in page.get_data(as_text=True)

    create_resp = client.post(
        "/api/ppt-notes",
        json={
            "company_name": "Microsoft",
            "target_role": "SDE-1",
            "team_product_focus": "Azure Cosmos DB distributed storage engine.",
            "compensation_bond_details": "No bond; relocation assistance included.",
            "tech_stack_mentioned": "C++, Rust, C#, Azure",
            "smart_questions": "- What trade-offs do you balance for tail latency in Cosmos DB?",
        },
    )
    assert create_resp.status_code == 201
    note_id = create_resp.get_json()["note"]["id"]

    search_resp = client.get("/api/ppt-notes?q=Cosmos")
    assert search_resp.status_code == 200
    assert search_resp.get_json()["count"] == 1

    export_resp = client.get(f"/api/ppt-notes/export.md?note_id={note_id}")
    assert export_resp.status_code == 200
    assert "text/markdown" in export_resp.headers["Content-Type"]
    assert "Microsoft_PPT_Notes.md" in export_resp.headers["Content-Disposition"]
    assert b"## Microsoft" in export_resp.data
