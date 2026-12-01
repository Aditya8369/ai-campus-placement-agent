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
from utils.database import get_analysis_by_id, list_recent_analyses
from utils.resume_builder import (
    ResumeBuilderError,
    extract_builder_prefill_from_analysis,
    generate_single_column_docx,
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
from utils.section_feedback import SectionFeedbackError, record_anonymous_feedback
from utils.summarize_feedback import summarize_section_feedback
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
@app.route("/resume-builder", methods=["GET"])
def resume_builder_page():
    recent_analyses = list_recent_analyses(limit=15, include_demo=True)
    requested_analysis_id = (request.args.get("analysis_id") or "").strip()

    target_record = None
    if requested_analysis_id:
        target_record = get_analysis_by_id(requested_analysis_id)
    elif recent_analyses:
        target_record = get_analysis_by_id(recent_analyses[0]["id"])

    prefill = extract_builder_prefill_from_analysis(target_record)
    return render_template(
        "resume_builder.html",
        prefill=prefill,
        recent_analyses=recent_analyses,
    )


@app.route("/api/resume-builder/export-docx", methods=["POST"])
def api_export_resume_docx():
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        docx_bytes = generate_single_column_docx(payload)
    except ResumeBuilderError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    raw_name = (
        (payload.get("contact") or {}).get("full_name")
        if isinstance(payload.get("contact"), dict)
        else payload.get("full_name")
    ) or "Resume"
    safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(raw_name).strip()).strip("_") or "Resume"
    filename = f"{safe_slug}_ATS_Resume.docx"

    return Response(
        docx_bytes,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
@app.route("/api/feedback/section", methods=["POST"])
@limiter.limit(getattr(Config, "RATE_LIMIT_DEFAULT", "100/minute"))
def api_submit_section_feedback():
    """
    Records anonymous thumbs-up / thumbs-down feedback for an individual report section.
    Accepts ONLY section_name, rating, and optional short reason; never stores
    resume text, analysis IDs, session IDs, or personal details.
    """
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        stored = record_anonymous_feedback(
            section_name=payload.get("section_name", ""),
            rating=payload.get("rating", ""),
            reason=payload.get("reason", ""),
        )
        return (
            jsonify(
                {
                    "success": True,
                    "message": "Thank you! Your anonymous section rating was recorded.",
                    "feedback": stored,
                }
            ),
            201,
        )
    except SectionFeedbackError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@app.route("/api/feedback/summary", methods=["GET"])
def api_get_section_feedback_summary():
    prompt_version = request.args.get("prompt_version") or None
    summary = summarize_section_feedback(prompt_version=prompt_version)
    return jsonify({"success": True, "summary": summary}), 200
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
