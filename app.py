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

@app.route("/applications", methods=["GET"])
def applications_tracker_page():
    user_id = _resolve_user_id()
    applications = list_applications(user_id=user_id, status_filter="all", sort_by="deadline", sort_dir="asc")
    urgent_count = sum(1 for item in applications if item.get("is_due_within_3_days"))
    return render_template(
        "applications.html",
        applications=applications,
        statuses=APPLICATION_STATUSES,
        urgent_count=urgent_count,
    )


@app.route("/api/applications", methods=["GET"])
def api_list_applications():
    user_id = _resolve_user_id()
    status_filter = request.args.get("status", "all")
    sort_by = request.args.get("sort_by", "deadline")
    sort_dir = request.args.get("sort_dir", "asc")
    try:
        items = list_applications(
            user_id=user_id,
            status_filter=status_filter,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
        return jsonify({"success": True, "applications": items}), 200
    except ApplicationTrackerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@app.route("/api/applications", methods=["POST"])
def api_create_application():
    user_id = _resolve_user_id()
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        created = create_application(user_id=user_id, data=payload)
        return jsonify({"success": True, "application": created}), 201
    except ApplicationTrackerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@app.route("/api/applications/<app_id>", methods=["PATCH", "PUT"])
def api_update_application(app_id: str):
    user_id = _resolve_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        updated = update_application(user_id=user_id, app_id=app_id, updates=payload)
        return jsonify({"success": True, "application": updated}), 200
    except ApplicationTrackerError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@app.route("/api/applications/<app_id>", methods=["DELETE"])
def api_delete_application(app_id: str):
    user_id = _resolve_user_id()
    deleted = delete_application(user_id=user_id, app_id=app_id)
    if not deleted:
        return jsonify({"success": False, "message": "Application not found."}), 404
    return jsonify({"success": True}), 200


@app.route("/api/applications/export", methods=["GET"])
def api_export_applications():
    user_id = _resolve_user_id()
    exported = export_applications_json(user_id=user_id)
    if request.args.get("download") == "true":
        return Response(
            json.dumps(exported, indent=2, ensure_ascii=False),
            mimetype="application/json",
            headers={
                "Content-Disposition": "attachment; filename=campus_applications.json"
            },
        )
    return jsonify(exported), 200


@app.route("/api/applications/import", methods=["POST"])
def api_import_applications():
    user_id = _resolve_user_id()
    replace_existing = str(request.args.get("replace", "false")).lower() == "true"

    if "file" in request.files and request.files["file"].filename:
        raw_content = request.files["file"].read().decode("utf-8", errors="replace")
        replace_existing = request.form.get("replace_existing") in ("true", "1", "on")
    else:
        body = request.get_json(silent=True)
        if body is None:
            return jsonify({"success": False, "message": "No JSON file or payload provided."}), 400
        if isinstance(body, dict) and "replace_existing" in body:
            replace_existing = bool(body["replace_existing"])
        raw_content = body

    try:
        summary = import_applications_json(
            user_id=user_id,
            raw_payload=raw_content,
            replace_existing=replace_existing,
        )
        return jsonify({"success": True, **summary}), 200
    except ApplicationTrackerError as exc:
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
