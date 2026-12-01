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
from utils.gd_coach import (
    GD_CATEGORIES,
    GDCoachError,
    evaluate_gd_response,
    get_topics_by_category,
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

@app.route("/group-discussion", methods=["GET"])
def group_discussion_page():
    initial_bundle = get_topics_by_category(category="technology", pick_random=False)
    return render_template(
        "group_discussion.html",
        categories=GD_CATEGORIES,
        initial_bundle=initial_bundle,
    )


@app.route("/api/gd/topics", methods=["GET"])
def api_gd_topics():
    category = request.args.get("category", "technology")
    pick_random = str(request.args.get("random", "false")).lower() in ("true", "1")
    try:
        bundle = get_topics_by_category(category=category, pick_random=pick_random)
        return jsonify({"success": True, **bundle}), 200
    except GDCoachError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@app.route("/api/gd/evaluate", methods=["POST"])
def api_gd_evaluate():
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        result = evaluate_gd_response(
            topic=payload.get("topic", ""),
            category=payload.get("category", "technology"),
            points_for=payload.get("points_for", ""),
            points_against=payload.get("points_against", ""),
            points_neutral=payload.get("points_neutral", ""),
            timed_mode=bool(payload.get("timed_mode", False)),
            seconds_used=payload.get("seconds_used"),
        )
        return jsonify({"success": True, "evaluation": result}), 200
    except GDCoachError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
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

@app.route("/outreach-generator", methods=["GET"])
def outreach_generator_page():
    return render_template("outreach.html", templates=OUTREACH_TEMPLATES)


@app.route("/api/generate-outreach", methods=["POST"])
@limiter.limit(getattr(Config, "RATE_LIMIT_OUTREACH", "20/hour"))
def api_generate_outreach():
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        draft = generate_outreach_draft(
            template_key=payload.get("template", ""),
            company=payload.get("company", ""),
            role=payload.get("role", ""),
            recipient_name=payload.get("recipient_name", ""),
            key_points=payload.get("key_points", ""),
        )
        return jsonify({"success": True, **draft}), 200
    except OutreachGeneratorError as exc:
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
