"""
Opt-In Public Portfolio Routes (#988).

Owner routes (login required):
- GET /portfolio, /portfolio/settings -> Portfolio builder, field toggles & preview link
- GET /portfolio/preview -> Live preview of exactly what will be published
- POST /api/portfolio/settings -> Save selected fields & toggles
- POST /api/portfolio/publish -> Publish public portfolio URL
- POST /api/portfolio/unpublish -> Immediately return 404 on the public URL
- POST /api/portfolio/regenerate-slug -> Rotate random slug

Public visitor routes (no login required, listed in public_endpoints):
- GET /u/<slug>, /p/<slug> -> Selective public portfolio view (404 when unpublished)
- POST /u/<slug>/report, /p/<slug>/report -> Report concern/abuse on a published page
"""

from __future__ import annotations

import logging
from typing import Any, Optional, Tuple

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    session as flask_session,
    url_for,
)

from utils.public_portfolio_service import PublicPortfolioService

logger = logging.getLogger(__name__)

portfolio_bp = Blueprint("portfolio", __name__)


def _resolve_portfolio_owner() -> Tuple[Optional[str], Any]:
    user_obj = flask_session.get("user")
    session_uid = (
        flask_session.get("user_id")
        or (user_obj.get("id") if isinstance(user_obj, dict) else None)
        or flask_session.get("student_id")
    )
    if not session_uid:
        if current_app.config.get("TESTING") and not current_app.config.get("ENFORCE_LOGIN_IN_TESTS"):
            return "default_student", None
        if request.path.startswith("/api/") or request.is_json:
            return None, (jsonify({"success": False, "error": "Authentication required."}), 401)
        return None, redirect(url_for("login", next=request.path))
    return str(session_uid).strip(), None


def _apply_robots_header(resp: Any, allow_indexing: bool) -> Any:
    if allow_indexing:
        resp.headers["X-Robots-Tag"] = "index, follow"
    else:
        resp.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return resp


@portfolio_bp.route("/portfolio", methods=["GET"])
@portfolio_bp.route("/portfolio/settings", methods=["GET"])
def portfolio_settings_view():
    """Renders the authenticated student's public portfolio builder & preview console (#988)."""
    owner_id, err_resp = _resolve_portfolio_owner()
    if err_resp is not None:
        return err_resp

    portfolio = PublicPortfolioService.get_owner_portfolio(owner_id)
    resp = make_response(
        render_template(
            "portfolio_settings.html",
            portfolio=portfolio,
            preview=portfolio["preview"],
            student_id=owner_id,
        )
    )
    resp.headers["Cache-Control"] = "no-store, private"
    return _apply_robots_header(resp, allow_indexing=False)


@portfolio_bp.route("/portfolio/preview", methods=["GET"])
def portfolio_preview_view():
    """Renders an exact owner-only preview before publishing (#988)."""
    owner_id, err_resp = _resolve_portfolio_owner()
    if err_resp is not None:
        return err_resp

    portfolio = PublicPortfolioService.get_owner_portfolio(owner_id)
    resp = make_response(
        render_template(
            "public_portfolio.html",
            portfolio=portfolio["preview"],
            is_preview=True,
        )
    )
    resp.headers["Cache-Control"] = "no-store, private"
    return _apply_robots_header(resp, allow_indexing=False)


@portfolio_bp.route("/api/portfolio/settings", methods=["GET", "POST", "PUT"])
def api_portfolio_settings():
    """Reads or updates selected portfolio content and visibility toggles (#988)."""
    owner_id, err_resp = _resolve_portfolio_owner()
    if err_resp is not None:
        return err_resp

    if request.method == "GET":
        portfolio = PublicPortfolioService.get_owner_portfolio(owner_id)
        resp = jsonify({"success": True, "portfolio": portfolio})
        resp.headers["Cache-Control"] = "no-store, private"
        return resp, 200

    payload = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    if not isinstance(payload, dict):
        payload = {}

    try:
        updated = PublicPortfolioService.save_portfolio_settings(owner_id, payload)
        return jsonify({"success": True, "portfolio": updated}), 200
    except Exception as exc:
        logger.error("Failed to save portfolio settings: %s", exc)
        return jsonify({"success": False, "error": "Failed to save portfolio settings."}), 400


@portfolio_bp.route("/api/portfolio/publish", methods=["POST"])
def api_portfolio_publish():
    """Publishes the student's portfolio using the current draft or submitted selections (#988)."""
    owner_id, err_resp = _resolve_portfolio_owner()
    if err_resp is not None:
        return err_resp

    payload = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    if not isinstance(payload, dict):
        payload = {}

    updated = PublicPortfolioService.publish_portfolio(owner_id, payload)
    return jsonify({
        "success": True,
        "portfolio": updated,
        "public_url": updated["public_path"],
    }), 200


@portfolio_bp.route("/api/portfolio/unpublish", methods=["POST"])
def api_portfolio_unpublish():
    """Immediately unpublishes the portfolio so the public slug returns 404 (#988)."""
    owner_id, err_resp = _resolve_portfolio_owner()
    if err_resp is not None:
        return err_resp

    updated = PublicPortfolioService.unpublish_portfolio(owner_id)
    return jsonify({
        "success": True,
        "portfolio": updated,
        "message": "Portfolio unpublished immediately.",
    }), 200


@portfolio_bp.route("/api/portfolio/regenerate-slug", methods=["POST"])
def api_portfolio_regenerate_slug():
    """Generates a new random slug, invalidating the previous public link (#988)."""
    owner_id, err_resp = _resolve_portfolio_owner()
    if err_resp is not None:
        return err_resp

    updated = PublicPortfolioService.regenerate_slug(owner_id)
    return jsonify({
        "success": True,
        "portfolio": updated,
        "public_url": updated["public_path"],
    }), 200


@portfolio_bp.route("/u/<slug>", methods=["GET"])
@portfolio_bp.route("/p/<slug>", methods=["GET"])
def view_public_portfolio(slug: str):
    """
    Public opt-in portfolio page accessible via random slug without authentication (#988).
    Returns 404 immediately if unpublished or missing, and sends X-Robots-Tag: noindex
    by default unless the student explicitly opted into search indexing.
    """
    public_view = PublicPortfolioService.get_published_portfolio_by_slug(slug)
    if public_view is None:
        resp = make_response(
            render_template("public_portfolio_not_found.html"),
            404,
        )
        return _apply_robots_header(resp, allow_indexing=False)

    resp = make_response(
        render_template(
            "public_portfolio.html",
            portfolio=public_view,
            is_preview=False,
        )
    )
    return _apply_robots_header(resp, allow_indexing=bool(public_view.get("allow_indexing")))


@portfolio_bp.route("/u/<slug>/report", methods=["POST"])
@portfolio_bp.route("/p/<slug>/report", methods=["POST"])
def report_public_portfolio(slug: str):
    """Allows visitors to report concerns about a published public portfolio page (#988)."""
    payload = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    if not isinstance(payload, dict):
        payload = {}

    reason = payload.get("reason", "inappropriate")
    details = payload.get("details", "")

    try:
        report = PublicPortfolioService.submit_report(slug=slug, reason=reason, details=details)
        if request.is_json or "application/json" in request.headers.get("Accept", ""):
            return jsonify({
                "success": True,
                "report": report,
                "message": "Thank you. Your report has been recorded for review.",
            }), 201
        flash("Thank you. Your report has been submitted for review.", "info")
        return redirect(url_for("portfolio.view_public_portfolio", slug=slug))
    except LookupError:
        resp = jsonify({"success": False, "error": "Portfolio not found."}) if request.is_json else make_response(
            render_template("public_portfolio_not_found.html"), 404
        )
        return (_apply_robots_header(resp, False), 404) if request.is_json else _apply_robots_header(resp, False)
