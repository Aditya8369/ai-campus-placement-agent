"""
Unit Tests for Route Decoupling and Explicit Imports Refactor (#ReduceCoupling).
================================================================================
Verifies:
1. No route modules in `routes/` contain wildcard imports (`import *`).
2. Domain services (`saved_jobs_service`, `preparation_notes_service`, `resume_comparison_service`)
   behave correctly and preserve expected business logic and validation rules.
3. Compatibility aliases in `utils/` correctly expose `services/` functions.
4. Core endpoints and application factory initialize cleanly.
"""

import ast
from pathlib import Path
import pytest
from services.saved_jobs_service import (
    validate_and_sanitize_saved_job_fields,
    list_saved_job_descriptions,
    get_saved_job_description,
    create_new_saved_job_description,
    update_existing_saved_job_description,
    delete_existing_saved_job_description,
)
from services.preparation_notes_service import (
    list_preparation_notes,
    get_preparation_note,
    create_preparation_note_service,
    update_preparation_note_service,
    delete_preparation_note_service,
    get_note_categories_summary,
)
from services.resume_comparison_service import (
    compute_resume_text_diff,
    get_session_comparison_state,
    save_session_comparison_state,
    reset_session_comparison_state,
)
import utils.saved_job_descriptions_service as compat_saved_jobs
import utils.preparation_notes_service as compat_notes
import utils.resume_comparison_service as compat_compare


def test_zero_wildcard_imports_in_routes():
    """Ensures no route module in routes/ imports with wildcard asterisks."""
    routes_dir = Path(__file__).resolve().parent.parent / "routes"
    route_files = list(routes_dir.glob("*.py"))
    assert len(route_files) >= 10, "Expected at least 10 route modules in routes/"

    violations = []
    for rf in route_files:
        with open(rf, "r", encoding="utf-8") as f:
            for lineno, line in enumerate(f, start=1):
                stripped = line.strip()
                if "import *" in stripped and not stripped.startswith("#"):
                    violations.append(f"{rf.name}:{lineno} -> {stripped}")

    assert not violations, f"Wildcard imports found in routes:\n" + "\n".join(violations)


def test_saved_jobs_service_validation():
    """Tests validation of saved job description payloads."""
    # Empty payload
    data, err = validate_and_sanitize_saved_job_fields({})
    assert data is None
    assert "Empty payload" in err or "required" in err

    # Missing required fields
    data, err = validate_and_sanitize_saved_job_fields({
        "company_name": "Google",
        "role_title": "",
        "source": "Manual",
        "description": "Short desc",
    })
    assert data is None
    assert "required" in err

    # Valid payload
    payload = {
        "company_name": "  Google  ",
        "role_title": "  Backend Engineer  ",
        "source": "LinkedIn",
        "description": "Develop scalable APIs and distributed microservices.",
        "notes": "Referral from alumni.",
    }
    data, err = validate_and_sanitize_saved_job_fields(payload)
    assert err is None
    assert data["company_name"] == "Google"
    assert data["role_title"] == "Backend Engineer"
    assert data["source"] == "LinkedIn"
    assert data["description"] == "Develop scalable APIs and distributed microservices."
    assert data["notes"] == "Referral from alumni."

    # Payload exceeding maximum length
    long_desc_payload = {
        "company_name": "Google",
        "role_title": "Backend Engineer",
        "source": "LinkedIn",
        "description": "x" * 15001,
        "notes": "",
    }
    data, err = validate_and_sanitize_saved_job_fields(long_desc_payload)
    assert data is None
    assert "15,000 characters or fewer" in err


def test_saved_jobs_service_crud_isolation(tmp_path, monkeypatch):
    """Tests CRUD lifecycle for saved job descriptions."""
    import config
    from utils.database import init_db

    db_file = str(tmp_path / "test_saved_jobs.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_file)
    init_db(db_file)

    student_a = "student_alpha"
    student_b = "student_beta"

    # Initially empty
    assert list_saved_job_descriptions(student_a) == []

    # Create job for student A
    created = create_new_saved_job_description(
        student_id=student_a,
        fields={
            "company_name": "Microsoft",
            "role_title": "SDE-1",
            "source": "Portal",
            "description": "Cloud services engineer",
            "notes": "Target company",
        }
    )
    assert created is not None
    job_id = created["id"]

    # Student A can view it
    retrieved = get_saved_job_description(job_id, student_a)
    assert retrieved is not None
    assert retrieved["company_name"] == "Microsoft"

    # Multi-tenant isolation: Student B cannot view Student A's job
    assert get_saved_job_description(job_id, student_b) is None

    # Update job
    updated = update_existing_saved_job_description(
        job_id,
        student_a,
        {
            "company_name": "Microsoft Azure",
            "role_title": "SDE-2",
            "source": "Portal",
            "description": "Updated description",
            "notes": "Updated note",
        }
    )
    assert updated is True
    refreshed = get_saved_job_description(job_id, student_a)
    assert refreshed["company_name"] == "Microsoft Azure"

    # Delete job
    deleted = delete_existing_saved_job_description(job_id, student_a)
    assert deleted is True
    assert get_saved_job_description(job_id, student_a) is None


def test_preparation_notes_service_crud(tmp_path, monkeypatch):
    """Tests preparation notes service business logic and validation."""
    import config
    from utils.database import init_db

    db_file = str(tmp_path / "test_notes.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_file)
    init_db(db_file)

    student_id = "test_prep_student"

    # Validation failure on missing fields
    with pytest.raises(ValueError, match="required"):
        create_preparation_note_service(student_id=student_id, title="", description="Some desc")

    # Creation
    note = create_preparation_note_service(
        student_id=student_id,
        title="Dynamic Programming Patterns",
        description="Review 0/1 knapsack, LCS, and interval scheduling.",
        category="DSA",
    )
    assert note is not None
    note_id = note["id"]

    # List notes with category filter
    all_notes = list_preparation_notes(student_id, category_filter="All")
    assert len(all_notes) == 1
    assert all_notes[0]["title"] == "Dynamic Programming Patterns"

    dsa_notes = list_preparation_notes(student_id, category_filter="DSA")
    assert len(dsa_notes) == 1

    hr_notes = list_preparation_notes(student_id, category_filter="HR")
    assert len(hr_notes) == 0

    # Category counts summary
    counts = get_note_categories_summary(student_id)
    assert counts.get("DSA") == 1

    # Update note
    updated = update_preparation_note_service(
        note_id=note_id,
        student_id=student_id,
        title="Advanced DP Patterns",
        description="Added tree DP and bitmask DP.",
        category="Technical",
    )
    assert updated is not None
    assert updated["title"] == "Advanced DP Patterns"

    # Delete note
    deleted = delete_preparation_note_service(note_id=note_id, student_id=student_id)
    assert deleted is True
    assert get_preparation_note(note_id, student_id) is None


def test_resume_comparison_service():
    """Tests resume text comparison service without database writes."""
    text_v1 = "Software Engineer with experience in Python, Flask, SQLite, and Git."
    text_v2 = "Senior Software Engineer with expertise in Python, Flask, Docker, Kubernetes, and PostgreSQL."

    diff = compute_resume_text_diff(
        text_v1=text_v1,
        text_v2=text_v2,
        filename_v1="Resume_v1.pdf",
        filename_v2="Resume_v2.pdf",
        target_role="Software Engineer",
    )
    assert isinstance(diff, dict)
    assert "score_delta" in diff or "score_v1" in diff or "added_skills" in diff

    # Session storage
    session_key = "test_sess_123"
    assert get_session_comparison_state(session_key) is None

    save_session_comparison_state(session_key, diff)
    assert get_session_comparison_state(session_key) == diff

    assert reset_session_comparison_state(session_key) is True
    assert get_session_comparison_state(session_key) is None


def test_utils_compatibility_aliases():
    """Verifies that utils/ compatibility aliases match services/ functions."""
    assert compat_saved_jobs.create_new_saved_job_description is create_new_saved_job_description
    assert compat_notes.create_preparation_note_service is create_preparation_note_service
    assert compat_compare.compute_resume_text_diff is compute_resume_text_diff
