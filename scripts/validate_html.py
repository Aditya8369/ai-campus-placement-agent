#!/usr/bin/env python3
"""
Key Pages HTML Validator Runner (#2322).
========================================
Renders key student-facing Flask pages against seeded SQLite fixtures, validates
the rendered HTML with `utils.html_validator`, enforces that duplicate IDs and
missing form labels ALWAYS fail, applies `.html-validator-baseline.json` for
tracked legacy tag/alt issues, and writes a Markdown job summary containing
each page's template name.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import pathlib
import sys
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.html_validator import (  # noqa: E402
    HTMLViolation,
    build_markdown_summary,
    load_baseline,
    partition_violations_with_baseline,
    save_baseline,
    validate_html_document,
)

# (route, default_template_name, requires_auth)
KEY_PAGE_SPECS: Tuple[Tuple[str, str, bool], ...] = (
    ("/", "index.html", False),
    ("/login", "login.html", False),
    ("/register", "register.html", False),
    ("/privacy", "privacy.html", False),
    ("/companies", "companies.html", False),
    ("/interview/academic-questions", "academic_questions_guide.html", False),
    ("/dashboard/fixture_analysis_1", "dashboard.html", True),
    ("/interview/fixture_analysis_1", "interview.html", True),
    ("/interview-history", "interview_history.html", True),
    ("/interview/question-bank", "interview_question_bank.html", False),
    ("/applications", "applications.html", True),
    ("/phone-screening", "phone_screening.html", True),
    ("/coding", "coding.html", True),
    ("/profile", "profile.html", True),
    ("/status", "status.html", False),
)


@contextlib.contextmanager
def _capture_rendered_templates(flask_app: Any):
    """Records template names rendered during a Flask request when blinker is installed."""
    recorded: List[str] = []
    try:
        from flask import template_rendered
    except Exception:
        yield recorded
        return

    def _listener(_sender, template, context, **extra):
        name = getattr(template, "name", None)
        if name:
            recorded.append(str(name))

    template_rendered.connect(_listener, flask_app)
    try:
        yield recorded
    finally:
        template_rendered.disconnect(_listener, flask_app)


def _seed_html_validation_fixtures() -> None:
    """Seeds deterministic placement analysis, interview session, and application fixtures."""
    from db.interviews import create_interview_session, update_interview_session
    from utils.database import create_user, get_db_connection, init_db, save_analysis

    init_db()

    create_user(
        user_id="fixture_student",
        name="Fixture Student",
        email="fixture.student@campus.example",
        password_hash="not-used-in-test-session",
    )

    fixture_results = {
        "ats_score": 82,
        "match_percentage": 78,
        "verdict": "Strong Match",
        "executive_summary": "Solid backend fundamentals with clear API design experience.",
        "summary": {
            "ats_score": 82,
            "match_percentage": 78,
            "target_ats": 75,
            "target_match": 75,
            "has_custom_jd": True,
            "verdict": "Strong Match",
        },
        "skill_gaps": [
            {
                "skill": "Distributed Caching",
                "severity": "moderate",
                "recommendation": "Review cache invalidation and TTL strategies.",
            }
        ],
        "roadmap": [
            {
                "week": 1,
                "focus": "System Design & Caching",
                "tasks": ["Build Redis cache-aside demo"],
            }
        ],
        "interview_questions": {
            "technical": ["Explain database indexing trade-offs."],
            "hr": ["Why are you interested in our engineering team?"],
            "behavioral": ["Tell me about a time you resolved a production bug."],
        },
    }

    save_analysis(
        analysis_id="fixture_analysis_1",
        resume_filename="fixture_resume.pdf",
        company_name="Acme Cloud",
        job_description="Backend Software Engineer working on APIs and distributed systems.",
        results_dict=fixture_results,
        student_id="fixture_student",
    )

    questions = [
        {
            "index": 0,
            "type": "Technical",
            "question": "Explain database indexing trade-offs.",
            "difficulty": "Intermediate",
            "is_behavioral": False,
        },
        {
            "index": 1,
            "type": "HR",
            "question": "Why are you interested in our engineering team?",
            "difficulty": "Intermediate",
            "is_behavioral": False,
        },
        {
            "index": 2,
            "type": "Behavioral",
            "question": "Tell me about a time you resolved a production bug.",
            "difficulty": "Intermediate",
            "is_behavioral": True,
        },
        {
            "index": 3,
            "type": "Technical",
            "question": "How does TCP congestion control avoid network collapse?",
            "difficulty": "Intermediate",
            "is_behavioral": False,
        },
        {
            "index": 4,
            "type": "Behavioral",
            "question": "Describe a project deadline conflict and how you resolved it.",
            "difficulty": "Intermediate",
            "is_behavioral": True,
        },
    ]
    create_interview_session("fixture_analysis_1", "fixture_analysis_1", questions)
    update_interview_session(
        interview_id="fixture_analysis_1",
        current_question_index=1,
        answers_list=[
            {
                "question_index": 0,
                "type": "Technical",
                "question": "Explain database indexing trade-offs.",
                "answer": "B-trees speed up lookups at the cost of extra write overhead.",
                "evaluation": {
                    "score": 85,
                    "technical_accuracy": 86,
                    "communication_score": 84,
                    "confidence_score": 85,
                    "verbal_clarity_score": 84,
                    "clarity": "Concise and accurate.",
                    "structure": "Direct explanation.",
                    "relevance": "Directly answered.",
                    "tip": "Add an example with composite index cardinality.",
                    "feedback": "Strong answer.",
                },
            }
        ],
        completed=False,
    )

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO job_applications (
                id, student_id, company_name, role_title, status, application_date, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "fixture_app_1",
                "fixture_student",
                "Acme Cloud",
                "Software Engineer",
                "Applied",
                "2026-10-01",
                "Applied via campus portal",
            ),
        )
        conn.commit()


def render_and_validate_key_pages(
    *,
    baseline_path: pathlib.Path,
    page_specs: Sequence[Tuple[str, str, bool]] = KEY_PAGE_SPECS,
) -> Dict[str, Any]:
    """
    Renders each configured page route against an isolated SQLite fixture DB,
    runs HTML validation, and partitions findings against the baseline file.
    """
    import config
    from app import app

    baseline_data = load_baseline(baseline_path)
    orig_db = config.DATABASE_PATH
    orig_base = config.BASE_DIR
    orig_testing = app.config.get("TESTING")
    orig_csrf = app.config.get("WTF_CSRF_ENABLED")
    orig_login_enforce = app.config.get("ENFORCE_LOGIN_IN_TESTS")

    all_violations: List[HTMLViolation] = []
    page_results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        config.DATABASE_PATH = os.path.join(tmpdir, "html_validation_fixtures.db")
        config.BASE_DIR = tmpdir
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        app.config["ENFORCE_LOGIN_IN_TESTS"] = False

        try:
            _seed_html_validation_fixtures()

            with app.test_client() as client:
                with client.session_transaction() as sess:
                    sess["user_id"] = "fixture_student"
                    sess["student_id"] = "fixture_student"
                    sess["user"] = {"id": "fixture_student", "name": "Fixture Student"}

                for route, expected_tpl, requires_auth in page_specs:
                    if not requires_auth:
                        with client.session_transaction() as sess:
                            sess.clear()
                    else:
                        with client.session_transaction() as sess:
                            sess["user_id"] = "fixture_student"
                            sess["student_id"] = "fixture_student"
                            sess["user"] = {"id": "fixture_student", "name": "Fixture Student"}

                    with _capture_rendered_templates(app) as captured_tpls:
                        resp = client.get(route, follow_redirects=True)

                    page_tpl = expected_tpl
                    for tpl_name in captured_tpls:
                        if tpl_name == expected_tpl:
                            page_tpl = tpl_name
                            break
                        if not tpl_name.startswith("_") and tpl_name != "base.html":
                            page_tpl = tpl_name
                            break

                    status_code = int(resp.status_code)
                    html_body = resp.get_data(as_text=True)

                    if status_code != 200:
                        page_violations = [
                            HTMLViolation(
                                rule_id="http-status",
                                severity="error",
                                page_name=route,
                                template_name=page_tpl,
                                line=1,
                                column=0,
                                element="document",
                                detail_key=f"status={status_code}",
                                message=f"Expected HTTP 200 rendering {route}, got {status_code}.",
                            )
                        ]
                    else:
                        page_violations = validate_html_document(
                            html_body,
                            page_name=route,
                            template_name=page_tpl,
                        )

                    all_violations.extend(page_violations)
                    failing, baselined = partition_violations_with_baseline(
                        page_violations, baseline_data
                    )
                    page_results.append({
                        "route": route,
                        "template": page_tpl,
                        "status_code": status_code,
                        "failing": [v.to_dict() for v in failing],
                        "baselined": [v.to_dict() for v in baselined],
                    })
        finally:
            config.DATABASE_PATH = orig_db
            config.BASE_DIR = orig_base
            if orig_testing is None:
                app.config.pop("TESTING", None)
            else:
                app.config["TESTING"] = orig_testing
            if orig_csrf is None:
                app.config.pop("WTF_CSRF_ENABLED", None)
            else:
                app.config["WTF_CSRF_ENABLED"] = orig_csrf
            if orig_login_enforce is None:
                app.config.pop("ENFORCE_LOGIN_IN_TESTS", None)
            else:
                app.config["ENFORCE_LOGIN_IN_TESTS"] = orig_login_enforce

    failing_total = sum(len(p["failing"]) for p in page_results)
    baselined_total = sum(len(p["baselined"]) for p in page_results)
    return {
        "passed": failing_total == 0,
        "pages_validated": len(page_results),
        "failing_count": failing_total,
        "baselined_count": baselined_total,
        "page_results": page_results,
        "all_violations": all_violations,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate rendered HTML across key application pages.")
    parser.add_argument(
        "--baseline",
        default=str(REPO_ROOT / ".html-validator-baseline.json"),
        help="Path to known-issues baseline JSON file.",
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="Write suppressible (non-duplicate-id, non-missing-label) findings to the baseline file.",
    )
    parser.add_argument(
        "--summary-file",
        default=os.environ.get("GITHUB_STEP_SUMMARY", ""),
        help="Optional Markdown summary destination (e.g. $GITHUB_STEP_SUMMARY).",
    )
    parser.add_argument(
        "--report",
        default="",
        help="Optional JSON report output file.",
    )
    args = parser.parse_args(argv)

    baseline_path = pathlib.Path(args.baseline)
    result = render_and_validate_key_pages(baseline_path=baseline_path)

    if args.update_baseline:
        written = save_baseline(baseline_path, result["all_violations"])
        print(f"Updated baseline {baseline_path} with {written} suppressible entries.")
        result = render_and_validate_key_pages(baseline_path=baseline_path)

    summary_md = build_markdown_summary(result["page_results"])
    print(summary_md)

    if args.summary_file:
        summary_target = pathlib.Path(args.summary_file)
        summary_target.parent.mkdir(parents=True, exist_ok=True)
        with summary_target.open("a", encoding="utf-8") as fh:
            fh.write(summary_md)

    if args.report:
        report_payload = {
            "passed": result["passed"],
            "pages_validated": result["pages_validated"],
            "failing_count": result["failing_count"],
            "baselined_count": result["baselined_count"],
            "page_results": result["page_results"],
        }
        pathlib.Path(args.report).write_text(
            json.dumps(report_payload, indent=2) + "\n", encoding="utf-8"
        )

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
