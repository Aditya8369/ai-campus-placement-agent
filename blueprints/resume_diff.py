import uuid
from flask import Blueprint, jsonify, render_template, request, session

from utils.resume_diff_engine import (
    ResumeDiffError,
    compare_resume_versions,
    delete_resume_version,
    get_max_resume_versions,
    list_resume_versions,
    rename_resume_version,
    save_resume_version,
)

resume_diff_bp = Blueprint("resume_diff", __name__)


def _resolve_diff_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@resume_diff_bp.route("/resume-diff", methods=["GET"])
def resume_diff_page():
    user_id = _resolve_diff_user_id()
    versions = list_resume_versions(user_id=user_id)
    max_versions = get_max_resume_versions()
    initial_comparison = None
    if len(versions) >= 2:
        initial_comparison = compare_resume_versions(
            user_id=user_id,
            base_version_id=versions[-2]["id"],
            target_version_id=versions[-1]["id"],
        )
    elif len(versions) == 1:
        initial_comparison = compare_resume_versions(
            user_id=user_id,
            base_version_id=versions[0]["id"],
            target_version_id=versions[0]["id"],
        )

    return render_template(
        "resume_diff.html",
        versions=versions,
        max_versions=max_versions,
        initial_comparison=initial_comparison,
    )


@resume_diff_bp.route("/api/resume-versions", methods=["GET"])
def api_list_resume_versions():
    user_id = _resolve_diff_user_id()
    versions = list_resume_versions(user_id=user_id)
    max_versions = get_max_resume_versions()
    return jsonify({
        "success": True,
        "count": len(versions),
        "max_versions": max_versions,
        "versions": versions,
    }), 200


@resume_diff_bp.route("/api/resume-versions", methods=["POST"])
def api_save_resume_version():
    user_id = _resolve_diff_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        saved = save_resume_version(user_id=user_id, payload=payload)
        return jsonify({
            "success": True,
            "version": saved,
            "max_versions": get_max_resume_versions(),
        }), 201
    except ResumeDiffError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@resume_diff_bp.route("/api/resume-versions/<version_id>", methods=["PATCH", "PUT"])
@resume_diff_bp.route("/api/resume-versions/<version_id>/rename", methods=["POST"])
def api_rename_resume_version(version_id: str):
    user_id = _resolve_diff_user_id()
    payload = request.get_json(silent=True) or {}
    new_label = payload.get("version_label") if payload.get("version_label") is not None else payload.get("label", "")
    try:
        updated = rename_resume_version(user_id=user_id, version_id=version_id, new_label=new_label)
        return jsonify({"success": True, "version": updated}), 200
    except ResumeDiffError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@resume_diff_bp.route("/api/resume-versions/<version_id>", methods=["DELETE"])
def api_delete_resume_version(version_id: str):
    user_id = _resolve_diff_user_id()
    try:
        deleted = delete_resume_version(user_id=user_id, version_id=version_id)
    except ResumeDiffError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
    if not deleted:
        return jsonify({"success": False, "message": "Resume revision not found."}), 404
    return jsonify({"success": True}), 200


@resume_diff_bp.route("/api/resume-versions/compare", methods=["POST"])
def api_compare_resume_versions():
    user_id = _resolve_diff_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        comparison = compare_resume_versions(
            user_id=user_id,
            base_version_id=payload.get("base_version_id", ""),
            target_version_id=payload.get("target_version_id", ""),
        )
        return jsonify({"success": True, "comparison": comparison}), 200
    except ResumeDiffError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
