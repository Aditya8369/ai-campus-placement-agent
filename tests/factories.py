"""
Reusable Synthetic Test Data Factories (#2447)
=============================================
Provides lightweight, overridable factory helpers for the core entities used
across the test suite:

- Students (``make_student`` / ``create_student``)
- Resumes (``make_resume`` / ``create_resume``)
- Analyses (``make_analysis`` / ``create_analysis``)
- Applications (``make_application`` / ``create_application``)

All data is synthetic (RFC 2606 ``@example.test`` emails, fictitious 555-01xx
numbers) and guarded against accidentally writing to a production database.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import itertools
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from typing import Any, Dict, Iterable, List, Optional
import uuid

import config

_COUNTER = itertools.count(1)
_REPO_ROOT = Path(__file__).resolve().parents[1].resolve()
_KNOWN_NON_TEST_FILENAMES = frozenset(
    {
        "placement_agent.db",
        "placement_agent_dev.db",
        "campus_agent.db",
        "app.db",
        "placement.db",
    }
)


class ProductionDataGuardError(RuntimeError):
    """Raised when a persisting factory targets a non-test / production database."""


def _next_seq() -> int:
    return next(_COUNTER)


def _is_temp_path(candidate: Path) -> bool:
    """Return True if ``candidate`` lives inside an OS or pytest temporary directory."""
    try:
        resolved = candidate.resolve()
    except OSError:
        resolved = candidate

    temp_roots = {Path(tempfile.gettempdir()).resolve(), Path("/tmp").resolve()}
    for root in temp_roots:
        if resolved == root or root in resolved.parents:
            return True

    parts_lower = [part.lower() for part in resolved.parts]
    if any("pytest" in part or part.startswith("tmp") for part in parts_lower):
        return True
    return resolved.name.lower().startswith("test_")


def assert_non_production_target(
    *,
    db_path: Optional[Any] = None,
    conn: Optional[sqlite3.Connection] = None,
    allowed_env_vars: Optional[Iterable[str]] = None,
) -> None:
    """
    Fail closed if a persisting factory call could touch a production database.

    Allows:
    - In-memory SQLite connections (``:memory:`` / ``file::memory:``)
    - Explicit SQLite files inside temporary directories or named ``test_*.db``
    - ``config.DATABASE_PATH`` when patched by tests to a temporary directory
    - Local test PostgreSQL DSNs targeting ``localhost`` / ``127.0.0.1`` when ``pytest`` runs
    """
    if conn is not None:
        try:
            db_rows = conn.execute("PRAGMA database_list").fetchall()
        except Exception:
            db_rows = []
        for row in db_rows:
            filename = row[2] if len(row) > 2 else ""
            if not filename:
                continue  # ':memory:' attached database has empty filename
            p = Path(filename)
            if p.name.lower() in _KNOWN_NON_TEST_FILENAMES and not _is_temp_path(p):
                raise ProductionDataGuardError(
                    f"Refusing to mutate non-test SQLite database '{filename}'. "
                    "Pass an in-memory connection or temporary db_path."
                )
        return

    if db_path is not None:
        raw_str = str(db_path).strip()
        if raw_str == ":memory:" or raw_str.startswith("file::memory:"):
            return
        target = Path(raw_str)
        if target.name.lower() in _KNOWN_NON_TEST_FILENAMES and not _is_temp_path(target):
            raise ProductionDataGuardError(
                f"Refusing to write factory records to non-test database '{target}'."
            )
        return

    # No explicit db_path/conn passed: verify implicit config / environment targets
    db_url = (
        os.getenv("DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or os.getenv("POSTGRES_PRISMA_URL")
        or ""
    ).strip()
    if db_url:
        lower_url = db_url.lower()
        is_local_pg = (
            ("localhost" in lower_url or "127.0.0.1" in lower_url)
            and os.getenv("PYTEST_CURRENT_TEST")
        )
        is_sqlite_mem = ":memory:" in lower_url
        if not (is_local_pg or is_sqlite_mem or "test" in lower_url):
            raise ProductionDataGuardError(
                "Refusing to write factory data while DATABASE_URL points to a live database. "
                "Pass an isolated db_path or sqlite3 ':memory:' connection."
            )

    cfg_path = getattr(config, "DATABASE_PATH", None) or getattr(
        getattr(config, "Config", None), "DATABASE_PATH", None
    )
    if not cfg_path:
        raise ProductionDataGuardError(
            "Cannot verify database target because DATABASE_PATH is unset."
        )
    cfg_file = Path(str(cfg_path))
    if not _is_temp_path(cfg_file):
        # Allow when explicit test harness patched/set an isolated non-prod file
        in_repo = _REPO_ROOT in cfg_file.resolve().parents or cfg_file.resolve() == _REPO_ROOT
        if in_repo or cfg_file.name.lower() in _KNOWN_NON_TEST_FILENAMES:
            raise ProductionDataGuardError(
                f"Refusing to write factory records to default/production path '{cfg_file}'. "
                "Pass db_path=tmp_path / 'test.db', pass conn=..., or patch config.DATABASE_PATH."
            )
    _ = allowed_env_vars


# ---------------------------------------------------------------------------
# Pure (Non-Persisting) Payload / Record Builders
# ---------------------------------------------------------------------------


def make_student(**overrides: Any) -> Dict[str, Any]:
    """
    Build a synthetic student user + profile dictionary without writing to any database.

    Any field can be overridden via keyword arguments (e.g. ``id``, ``student_id``,
    ``name``, ``email``, ``college``, ``department``, ``cgpa``, ``skills``).
    """
    seq = _next_seq()
    student_id = str(overrides.pop("student_id", None) or overrides.pop("id", None) or f"stu-test-{seq:04d}")
    name = str(overrides.pop("name", None) or overrides.pop("full_name", None) or f"Test Student {seq}")
    email = str(overrides.pop("email", f"{student_id}@example.test")).strip().lower()
    password = str(overrides.pop("password", "TestPass123!"))
    password_hash = str(overrides.pop("password_hash", f"pbkdf2:test:{uuid.uuid4().hex[:12]}"))

    skills = overrides.pop("skills", ["Python", "SQL", "FastAPI", "Docker"])
    if isinstance(skills, str):
        skills = [s.strip() for s in skills.split(",") if s.strip()]

    record: Dict[str, Any] = {
        "id": student_id,
        "student_id": student_id,
        "name": name,
        "full_name": name,
        "email": email,
        "password": password,
        "password_hash": password_hash,
        "phone": "555-0199",
        "college": "Example Institute of Technology",
        "department": "Computer Science & Engineering",
        "grad_year": 2026,
        "cgpa": 8.6,
        "backlogs": 0,
        "target_role": "Backend Software Engineer",
        "target_company": "Acme Cloud",
        "skills": list(skills),
        "linkedin_url": f"https://linkedin.example.test/in/{student_id}",
        "github_url": f"https://github.example.test/{student_id}",
    }
    record.update(overrides)
    # Keep paired aliases synchronized if caller passed only one
    record["id"] = record["student_id"]
    record["full_name"] = record["name"]
    return record


build_student = make_student


def make_resume(student_id: Optional[str] = None, **overrides: Any) -> Dict[str, Any]:
    """
    Build a synthetic resume record (compatible with ``save_resume_version`` and
    ``ResumeLibraryService``) without touching any database.
    """
    seq = _next_seq()
    owner_id = str(student_id or overrides.pop("user_id", None) or f"stu-test-{seq:04d}")
    resume_id = str(overrides.pop("id", f"res-test-{seq:04d}"))
    label = str(
        overrides.pop("label", None)
        or overrides.pop("version_label", None)
        or f"v{seq} - Backend Tailored"
    )
    target_role = str(
        overrides.pop("target_role", None)
        or overrides.pop("role_focus", None)
        or "Backend Software Engineer"
    )
    target_company = str(overrides.pop("target_company", "Acme Corp"))
    default_text = (
        f"Test Candidate {seq} | {owner_id}@example.test | +1-555-0142\n"
        "Summary\nComputer Science undergraduate focused on resilient backend APIs.\n"
        "Skills\nPython, SQL, FastAPI, Docker, PostgreSQL, Redis, Git\n"
        "Experience\nEngineered REST APIs handling 5000 requests/min and cut p95 latency by 35%.\n"
        "Projects\nBuilt placement tracker with SQLite foreign keys and automated tests.\n"
        "Education\nB.Tech Computer Science, Example Institute of Technology, CGPA 8.7\n"
    )
    resume_text = str(
        overrides.pop("resume_text", None)
        or overrides.pop("extracted_text", None)
        or overrides.pop("text", None)
        or default_text
    )

    record: Dict[str, Any] = {
        "id": resume_id,
        "student_id": owner_id,
        "user_id": owner_id,
        "label": label,
        "version_label": label,
        "role_focus": target_role,
        "target_role": target_role,
        "target_company": target_company,
        "resume_filename": str(overrides.pop("resume_filename", f"resume_{seq}.pdf")),
        "resume_text": resume_text,
        "extracted_text": resume_text,
        "text": resume_text,
        "ats_score": overrides.pop("ats_score", 84.0),
    }
    record.update(overrides)
    return record


build_resume = make_resume


def make_analysis(student_id: Optional[str] = None, **overrides: Any) -> Dict[str, Any]:
    """
    Build a synthetic analysis dictionary compatible with ``save_analysis``,
    provenance helpers, cache tests, and dashboard rendering.
    """
    seq = _next_seq()
    owner_id = str(student_id or overrides.pop("user_id", None) or f"stu-test-{seq:04d}")
    analysis_id = str(overrides.pop("analysis_id", None) or overrides.pop("id", None) or f"ana-test-{seq:04d}")
    company_name = str(overrides.pop("company_name", "Acme Corp"))
    target_role = str(overrides.pop("target_role", "Software Engineer"))
    ats_score = overrides.pop("ats_score", 85)
    match_percentage = overrides.pop("match_percentage", 80)
    missing_skills = list(overrides.pop("missing_skills", []))
    matched_skills = list(overrides.pop("matched_skills", ["Python", "SQL", "Docker"]))
    summary = str(overrides.pop("summary", "Strong backend engineering alignment."))
    resume_text = overrides.pop("resume_text", None)

    default_results: Dict[str, Any] = {
        "resume_analysis": {
            "ats_score": ats_score,
            "summary": summary,
            "strengths": ["Clear quantified backend metrics"],
            "improvements": ["Add Kubernetes deployment example"],
        },
        "job_match": {
            "match_percentage": match_percentage,
            "target_role": target_role,
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
        },
        "skill_gap": [
            {"skill": sk, "importance": "Medium", "difficulty": "Intermediate"}
            for sk in missing_skills
        ],
        "interview_questions": {
            "technical": ["How do you design idempotent API endpoints?"],
            "hr": ["Tell me about a challenging project trade-off."],
        },
    }
    if resume_text is not None:
        default_results["resume_text"] = resume_text

    custom_results = overrides.pop("results", None) or overrides.pop("results_dict", None)
    results_payload = custom_results if isinstance(custom_results, dict) else default_results

    record: Dict[str, Any] = {
        "id": analysis_id,
        "analysis_id": analysis_id,
        "student_id": owner_id,
        "resume_filename": str(overrides.pop("resume_filename", f"resume_{seq}.pdf")),
        "company_name": company_name,
        "target_role": target_role,
        "job_description": str(
            overrides.pop(
                "job_description",
                f"{target_role} with Python, SQL, REST APIs, and distributed systems.",
            )
        ),
        "resume_text": resume_text if resume_text is not None else "Python, SQL, REST APIs, Docker",
        "results": results_payload,
        "results_dict": results_payload,
        "created_at": str(
            overrides.pop("created_at", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
        ),
    }
    record.update(overrides)
    record["id"] = record["analysis_id"]
    record["results_dict"] = record["results"]
    return record


build_analysis = make_analysis


def make_application(student_id: Optional[str] = None, **overrides: Any) -> Dict[str, Any]:
    """
    Build a synthetic job application dictionary compatible with both
    ``save_job_application`` (``job_applications``) and ``create_application`` (tracker v2).
    """
    seq = _next_seq()
    owner_id = str(student_id or overrides.pop("user_id", None) or f"stu-test-{seq:04d}")
    app_id = str(overrides.pop("app_id", None) or overrides.pop("id", None) or f"app-test-{seq:04d}")
    company = str(overrides.pop("company_name", None) or overrides.pop("company", None) or f"Company {seq}")
    role = str(overrides.pop("role_title", None) or overrides.pop("role", None) or "Software Engineer")
    status = str(overrides.pop("status", "Applied"))
    app_date = str(overrides.pop("application_date", date.today().isoformat()))
    deadline = str(overrides.pop("deadline_date", None) or overrides.pop("deadline", None) or "2027-01-15")
    url = str(
        overrides.pop("job_url", None)
        or overrides.pop("link", None)
        or f"https://careers.example.test/jobs/{seq}"
    )
    notes = str(overrides.pop("notes", f"Applied cleanly with tailored resume #{seq}."))

    record: Dict[str, Any] = {
        "id": app_id,
        "app_id": app_id,
        "student_id": owner_id,
        "user_id": owner_id,
        "company_name": company,
        "company": company,
        "role_title": role,
        "role": role,
        "status": status,
        "application_date": app_date,
        "deadline_date": deadline,
        "deadline": deadline,
        "job_url": url,
        "link": url,
        "notes": notes,
        "location": str(overrides.pop("location", "Remote")),
        "job_type": str(overrides.pop("job_type", "Full-Time")),
        "experience_level": str(overrides.pop("experience_level", "Entry-Level")),
    }
    record.update(overrides)
    record["id"] = record["app_id"]
    return record


build_application = make_application


# ---------------------------------------------------------------------------
# Guarded SQLite-Persisting Helpers
# ---------------------------------------------------------------------------


def _table_columns(conn: sqlite3.Connection, table: str) -> List[str]:
    rows = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    return [row[1] for row in rows]


def create_student(
    *,
    db_path: Optional[Any] = None,
    conn: Optional[sqlite3.Connection] = None,
    with_profile: bool = False,
    **overrides: Any,
) -> Dict[str, Any]:
    """
    Create and persist a synthetic student user (and optional student_profiles row)
    into an isolated non-production database.
    """
    assert_non_production_target(db_path=db_path, conn=conn)
    data = make_student(**overrides)

    if conn is not None:
        cols = set(_table_columns(conn, "users"))
        if {"id", "name", "email", "password_hash"}.issubset(cols):
            conn.execute(
                "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
                (data["id"], data["name"], data["email"], data["password_hash"]),
            )
        elif {"id", "email"}.issubset(cols):
            conn.execute(
                "INSERT INTO users (id, email) VALUES (?, ?)",
                (data["id"], data["email"]),
            )
        else:
            raise ValueError(f"Unsupported 'users' schema columns: {sorted(cols)}")
        conn.commit()
        return data

    # Route through db.users with explicit db_path isolation when provided
    from db.connection import transaction
    from db.users import create_user

    if db_path is not None:
        with transaction(str(db_path)) as cursor:
            cursor.execute(
                "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
                (data["id"], data["name"], data["email"], data["password_hash"]),
            )
    else:
        created = create_user(data["id"], data["name"], data["email"], data["password_hash"])
        if not created:
            raise ValueError(f"Student '{data['id']}' or email '{data['email']}' already exists.")

    if with_profile:
        from db.coding_practice import save_student_profile

        save_student_profile(
            student_id=data["student_id"],
            full_name=data["full_name"],
            email=data["email"],
            phone=data["phone"],
            department=data["department"],
            grad_year=data["grad_year"],
            cgpa=data["cgpa"],
            backlogs=data["backlogs"],
            target_role=data["target_role"],
            target_company=data["target_company"],
            skills=data["skills"],
            linkedin_url=data["linkedin_url"],
            github_url=data["github_url"],
            college=data["college"],
        )
    return data


def create_resume(
    student_id: Optional[str] = None,
    *,
    target: str = "version",
    db_path: Optional[Any] = None,
    conn: Optional[sqlite3.Connection] = None,
    max_versions: Optional[int] = None,
    **overrides: Any,
) -> Dict[str, Any]:
    """
    Create and persist a synthetic resume record into ``resume_versions``
    (``target="version"``) or ``student_resumes`` (``target="library"``) in a non-production DB.
    """
    assert_non_production_target(db_path=db_path, conn=conn)
    data = make_resume(student_id=student_id, **overrides)

    if target == "library":
        from utils.resume_library_service import ResumeLibraryService

        svc = ResumeLibraryService()
        saved = svc.create_resume(
            student_id=data["student_id"],
            label=data["label"],
            role_focus=data["role_focus"],
            extracted_text=data["extracted_text"],
            resume_filename=data["resume_filename"],
        )
        return {**data, **saved}

    if conn is not None:
        conn.execute(
            """
            INSERT INTO resume_versions (
                id, user_id, version_label, target_company, target_role, resume_text
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                data["id"],
                data["user_id"],
                data["version_label"],
                data["target_company"],
                data["target_role"],
                data["resume_text"],
            ),
        )
        conn.commit()
        return data

    from utils.resume_diff_engine import save_resume_version

    kwargs: Dict[str, Any] = {
        "user_id": data["user_id"],
        "payload": {
            "version_label": data["version_label"],
            "target_company": data["target_company"],
            "target_role": data["target_role"],
            "resume_text": data["resume_text"],
            "ats_score": data.get("ats_score"),
        },
        "db_path": str(db_path) if db_path is not None else None,
    }
    if max_versions is not None:
        kwargs["max_versions"] = max_versions

    saved = save_resume_version(**kwargs)
    return {**data, **saved}


def create_analysis(
    student_id: Optional[str] = None,
    *,
    db_path: Optional[Any] = None,
    conn: Optional[sqlite3.Connection] = None,
    **overrides: Any,
) -> Dict[str, Any]:
    """
    Create and persist a synthetic analysis record into ``analyses`` in a non-production DB.
    """
    assert_non_production_target(db_path=db_path, conn=conn)
    data = make_analysis(student_id=student_id, **overrides)

    if conn is not None:
        cols = set(_table_columns(conn, "analyses"))
        results_json = json.dumps(data["results"])
        if {"id", "company_name", "resume_text", "job_description", "results_json", "student_id"}.issubset(cols):
            conn.execute(
                """
                INSERT INTO analyses (
                    id, company_name, resume_text, job_description, results_json, student_id
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    data["id"],
                    data["company_name"],
                    data["resume_text"],
                    data["job_description"],
                    results_json,
                    data["student_id"],
                ),
            )
        elif {"id", "resume_filename", "company_name", "job_description", "results_json", "student_id"}.issubset(cols):
            conn.execute(
                """
                INSERT INTO analyses (
                    id, resume_filename, company_name, job_description, results_json, student_id
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    data["id"],
                    data["resume_filename"],
                    data["company_name"],
                    data["job_description"],
                    results_json,
                    data["student_id"],
                ),
            )
        elif {"id", "student_id"}.issubset(cols):
            conn.execute(
                "INSERT INTO analyses (id, student_id) VALUES (?, ?)",
                (data["id"], data["student_id"]),
            )
        else:
            raise ValueError(f"Unsupported 'analyses' schema columns: {sorted(cols)}")
        conn.commit()
        return data

    if db_path is not None:
        raw = sqlite3.connect(str(db_path))
        raw.execute("PRAGMA foreign_keys = ON")
        try:
            return create_analysis(conn=raw, **data)
        finally:
            raw.close()

    from db.analyses import save_analysis

    save_analysis(
        analysis_id=data["analysis_id"],
        resume_filename=data["resume_filename"],
        company_name=data["company_name"],
        job_description=data["job_description"],
        results_dict=data["results"],
        student_id=data["student_id"],
        target_role=data["target_role"],
    )
    return data


def create_application(
    student_id: Optional[str] = None,
    *,
    target: str = "job_applications",
    db_path: Optional[Any] = None,
    conn: Optional[sqlite3.Connection] = None,
    **overrides: Any,
) -> Dict[str, Any]:
    """
    Create and persist a synthetic application record into ``job_applications``
    (default) or ``placement_applications`` (``target="tracker"``) in a non-production DB.
    """
    assert_non_production_target(db_path=db_path, conn=conn)
    data = make_application(student_id=student_id, **overrides)

    if target == "tracker":
        from utils.application_tracker import create_application as create_tracker_app

        saved = create_tracker_app(
            user_id=data["user_id"],
            data={
                "company": data["company"],
                "role": data["role"],
                "link": data["link"],
                "deadline": data["deadline"],
                "status": str(data["status"]).lower().replace(" ", "_"),
                "notes": data["notes"],
            },
            db_path=str(db_path) if db_path is not None else None,
        )
        return {**data, **saved}

    if conn is not None:
        cols = set(_table_columns(conn, "job_applications"))
        if {"id", "student_id", "company_name", "role_title", "status"}.issubset(cols):
            conn.execute(
                """
                INSERT INTO job_applications (
                    id, student_id, company_name, role_title, status,
                    application_date, job_url, notes, deadline_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                if "deadline_date" in cols
                else """
                INSERT INTO job_applications (
                    id, student_id, company_name, role_title, status
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    data["id"],
                    data["student_id"],
                    data["company_name"],
                    data["role_title"],
                    data["status"],
                    data["application_date"],
                    data["job_url"],
                    data["notes"],
                    data["deadline_date"],
                )
                if "deadline_date" in cols
                else (
                    data["id"],
                    data["student_id"],
                    data["company_name"],
                    data["role_title"],
                    data["status"],
                ),
            )
        elif {"id", "student_id"}.issubset(cols):
            conn.execute(
                "INSERT INTO job_applications (id, student_id) VALUES (?, ?)",
                (data["id"], data["student_id"]),
            )
        else:
            raise ValueError(f"Unsupported 'job_applications' schema columns: {sorted(cols)}")
        conn.commit()
        return data

    from db.tracker import save_job_application

    save_job_application(
        app_id=data["app_id"],
        student_id=data["student_id"],
        company_name=data["company_name"],
        role_title=data["role_title"],
        status=data["status"],
        application_date=data["application_date"],
        job_url=data["job_url"],
        notes=data["notes"],
        location=data["location"],
        job_type=data["job_type"],
        experience_level=data["experience_level"],
        deadline_date=data["deadline_date"],
        db_path=str(db_path) if db_path is not None else None,
    )
    return data
