"""
Main application entry point for AI Campus Placement Agent.
Exports `app = create_app()` for WSGI servers and local development (#553).
"""

import click
from flask import jsonify
from routes import create_app
from routes.common import (
    APPLICATION_STAGES,
    WALKTHROUGH_STEPS_CATALOG,
    get_available_companies,
    coordinator_agent,
    live_interview_agent,
    save_resume_review_cache,
    get_resume_review_cache,
    _is_student_authorized,
    _extract_and_validate_resume,
    get_analysis,
    get_db_connection,
    get_valid_password_reset_token,
    extract_text_from_file,
)
from utils.demo_manager import DemoResetEnvironmentError, reset_demo_data

app = create_app()


__all__ = [
    "app",
    "create_app",
    "APPLICATION_STAGES",
    "WALKTHROUGH_STEPS_CATALOG",
    "get_available_companies",
    "coordinator_agent",
    "live_interview_agent",
    "save_resume_review_cache",
    "get_resume_review_cache",
    "_is_student_authorized",
    "_extract_and_validate_resume",
    "get_analysis",
    "get_db_connection",
    "get_valid_password_reset_token",
    "extract_text_from_file",
]


@app.cli.command("reset-demo")
@click.option("--db-path", default=None, help="Optional SQLite database path override.")
def reset_demo_cli(db_path: str | None) -> None:
    """Development-only command to reset and reload demo account & sample reports."""
    try:
        summary = reset_demo_data(db_path=db_path)
    except DemoResetEnvironmentError as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(
        f"Demo data reset complete in '{summary['environment']}' mode. "
        f"Created demo account '{summary['created_demo_account']['id']}' and "
        f"{len(summary['created_demo_report_ids'])} sample reports "
        f"(preserved {summary['preserved_real_analyses_count']} real user analyses)."
    )


@app.route("/api/dev/reset-demo", methods=["POST"])
def api_reset_demo():
    """
    Development-only HTTP endpoint to reload demo data.
    Refuses with HTTP 403 outside development/testing environments.
    """
    try:
        summary = reset_demo_data()
        return jsonify(summary), 200
    except DemoResetEnvironmentError as exc:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Environment Not Allowed",
                    "message": str(exc),
                }
            ),
            403,
        )


if __name__ == "__main__":
    app.run(debug=True, port=5000)