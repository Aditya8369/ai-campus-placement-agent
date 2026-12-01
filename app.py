"""
Main application entry point for AI Campus Placement Agent.
Exports `app = create_app()` for WSGI servers and local development (#553).
"""

import os
import json
import uuid
import sys
import logging
import click
from flask import Flask, Response, jsonify, render_template, request, sessionfrom routes import create_app
from utils.application_tracker import (
    APPLICATION_STATUSES,
    ApplicationTrackerError,
    create_application,
    delete_application,
    export_applications_json,
    import_applications_json,
    list_applications,
    update_application,
)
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
from utils.intro_builder import (
    DURATION_TIERS,
    IntroBuilderError,
    generate_introduction_versions,
)
from utils.demo_manager import DemoResetEnvironmentError, reset_demo_data
def _resolve_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    new_uid = f"user-{uuid.uuid4().hex}"
    session["user_id"] = new_uid
    return new_uid
logger = logging.getLogger(__name__)

app = create_app()


def get_startup_debug_mode() -> bool:
    """
    Safely determines whether Flask debug mode should be enabled during startup (#DisableDebug).

    Fail-closed policy:
    1. If running in a production or serverless environment (APP_ENV=production,
       FLASK_ENV=production, or VERCEL=1), debug mode is strictly forbidden to prevent
       interactive debugger code execution vulnerabilities and internal stack leaks.
    2. In non-production environments:
       - Enabled if FLASK_DEBUG is explicitly truthy ('1', 'true', 'yes', 'on')
       - Enabled if '--debug' CLI argument is passed
       - Enabled if APP_ENV or FLASK_ENV is explicitly 'development'
       - Disabled otherwise (safe development default).
    """
    app_env = os.getenv("APP_ENV", os.getenv("FLASK_ENV", "")).strip().lower()
    is_prod = (
        app_env == "production"
        or os.getenv("VERCEL") == "1"
    )

    if is_prod:
        if "--debug" in sys.argv or os.getenv("FLASK_DEBUG", "").strip().lower() in ("1", "true", "yes", "on"):
            logger.warning("Refusing to enable Flask debug mode in production environment.")
        return False

    raw_debug = os.getenv("FLASK_DEBUG", "").strip().lower()
    if raw_debug in ("1", "true", "yes", "on"):
        return True
    if raw_debug in ("0", "false", "no", "off"):
        return False

    if "--debug" in sys.argv:
        return True

    if app_env == "development":
        return True

    return False


__all__ = [
    "app",
    "create_app",
    "get_startup_debug_mode",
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

@app.route("/intro-builder", methods=["GET"])
def intro_builder_page():
    analysis_id = (request.args.get("analysis_id") or "").strip()
    prefill_resume = ""
    prefill_role = ""
    prefill_company = ""

    if analysis_id:
        record = get_analysis_by_id(analysis_id)
        if record:
            prefill_resume = record.get("resume_text") or ""
            prefill_role = record.get("target_role") or ""
            prefill_company = record.get("company_name") or ""

    recent_analyses = list_recent_analyses(limit=10)
    return render_template(
        "intro_builder.html",
        tiers=DURATION_TIERS,
        recent_analyses=recent_analyses,
        prefill_resume=prefill_resume,
        prefill_role=prefill_role,
        prefill_company=prefill_company,
    )


@app.route("/api/intro/generate", methods=["POST"])
def api_generate_introduction():
    payload = request.get_json(silent=True) or request.form.to_dict()
    resume_text = (payload.get("resume_text") or "").strip()
    analysis_id = (payload.get("analysis_id") or "").strip()

    if not resume_text and analysis_id:
        record = get_analysis_by_id(analysis_id)
        if record:
            resume_text = record.get("resume_text") or ""

    try:
        result = generate_introduction_versions(
            resume_text=resume_text,
            target_role=payload.get("target_role", ""),
            company_name=payload.get("company_name", ""),
        )
        return jsonify({"success": True, **result}), 200
    except IntroBuilderError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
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
    debug = get_startup_debug_mode()
    port = int(os.getenv("PORT", 5000))
    # When debug mode is active in development, bind to 127.0.0.1 to prevent exposing the debugger over network
    default_host = "127.0.0.1" if debug else "0.0.0.0"
    host = os.getenv("HOST", default_host)

    if debug:
        print(f" * Starting development server on http://{host}:{port} (Debug: ON)")
    else:
        print(f" * Starting server on http://{host}:{port} (Debug: OFF - Safe Startup)")

    app.run(host=host, port=port, debug=debug)
