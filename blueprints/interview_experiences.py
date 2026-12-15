from flask import Blueprint, Response, jsonify, render_template, request

from utils.interview_exp_store import (
    VALID_DIFFICULTIES,
    VALID_VERDICTS,
    InterviewExperienceError,
    create_interview_experience,
    delete_interview_experience,
    export_interview_experiences,
    search_interview_experiences,
)

interview_experiences_bp = Blueprint("interview_experiences", __name__)


@interview_experiences_bp.route("/interview-experiences", methods=["GET"])
def interview_experiences_page():
    archive = search_interview_experiences()
    return render_template(
        "interview_experiences.html",
        difficulties=VALID_DIFFICULTIES,
        verdicts=VALID_VERDICTS,
        archive=archive,
    )


@interview_experiences_bp.route("/api/interview-experiences", methods=["GET"])
def api_search_interview_experiences():
    company = request.args.get("company", "")
    role = request.args.get("role", "")
    difficulty = request.args.get("difficulty", "all")
    verdict = request.args.get("verdict", "all")

    try:
        archive = search_interview_experiences(
            company_query=company,
            role_query=role,
            difficulty=difficulty,
            verdict=verdict,
        )
        return jsonify({"success": True, **archive}), 200
    except InterviewExperienceError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@interview_experiences_bp.route("/api/interview-experiences", methods=["POST"])
def api_create_interview_experience():
    payload = request.get_json(silent=True) or {}
    try:
        created = create_interview_experience(payload)
        return jsonify({"success": True, "experience": created}), 201
    except InterviewExperienceError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@interview_experiences_bp.route("/api/interview-experiences/<exp_id>", methods=["DELETE"])
def api_delete_interview_experience(exp_id: str):
    deleted = delete_interview_experience(exp_id)
    if not deleted:
        return jsonify({"success": False, "message": "Interview experience record not found."}), 404
    return jsonify({"success": True}), 200


@interview_experiences_bp.route("/api/interview-experiences/export", methods=["GET"])
def api_export_interview_experiences():
    fmt = request.args.get("format", "markdown")
    company = request.args.get("company", "")
    role = request.args.get("role", "")
    difficulty = request.args.get("difficulty", "all")
    verdict = request.args.get("verdict", "all")

    try:
        archive = search_interview_experiences(
            company_query=company,
            role_query=role,
            difficulty=difficulty,
            verdict=verdict,
        )
        content, mimetype, filename = export_interview_experiences(archive, export_format=fmt)
        return Response(
            content,
            mimetype=mimetype,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            },
        )
    except InterviewExperienceError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
