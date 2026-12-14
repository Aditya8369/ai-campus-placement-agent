from flask import Blueprint, Response, jsonify, render_template, request

from utils.github_auditor_engine import (
    GitHubAuditorError,
    audit_github_readme,
    build_readme_skeleton,
)

github_auditor_bp = Blueprint("github_auditor", __name__)


@github_auditor_bp.route("/github-auditor", methods=["GET"])
def github_auditor_page():
    default_skeleton = build_readme_skeleton()
    return render_template(
        "github_auditor.html",
        default_skeleton=default_skeleton,
    )


@github_auditor_bp.route("/api/github-auditor/audit", methods=["POST"])
def api_audit_github_readme():
    payload = request.get_json(silent=True) or {}
    try:
        report = audit_github_readme(
            readme_text=str(payload.get("readme_text") or ""),
            repo_name=str(payload.get("repo_name") or ""),
            repo_summary=str(payload.get("repo_summary") or ""),
            tech_stack=str(payload.get("tech_stack") or ""),
            github_handle=str(payload.get("github_handle") or ""),
        )
        return jsonify({"success": True, "report": report}), 200
    except GitHubAuditorError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@github_auditor_bp.route("/api/github-auditor/skeleton.md", methods=["POST"])
def api_download_readme_skeleton():
    payload = request.get_json(silent=True) or {}
    skeleton = build_readme_skeleton(
        repo_name=str(payload.get("repo_name") or "Campus-Placement-Platform"),
        repo_summary=str(payload.get("repo_summary") or ""),
        tech_stack=str(payload.get("tech_stack") or ""),
        github_handle=str(payload.get("github_handle") or "Aditya8369"),
    )
    return Response(
        skeleton,
        mimetype="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="README.md"'
        },
    )
