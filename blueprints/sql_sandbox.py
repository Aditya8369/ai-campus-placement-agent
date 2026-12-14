from flask import Blueprint, jsonify, render_template, request

from utils.sql_practice_runner import (
    SQLSandboxError,
    execute_sql_challenge_submission,
    get_sql_challenge,
    load_sql_challenges,
)

sql_sandbox_bp = Blueprint("sql_sandbox", __name__)


def _sanitize_challenge_for_client(challenge: dict) -> dict:
    return {
        "id": challenge["id"],
        "title": challenge["title"],
        "difficulty": challenge["difficulty"],
        "company_tags": challenge.get("company_tags", []),
        "problem_statement": challenge["problem_statement"],
        "tables": challenge.get("tables", []),
        "starter_query": challenge.get("starter_query", ""),
        "hint": challenge.get("hint", ""),
        "reference_solution": challenge.get("reference_solution", ""),
    }


@sql_sandbox_bp.route("/sql-sandbox", methods=["GET"])
def sql_sandbox_page():
    challenges = load_sql_challenges()
    selected_id = (request.args.get("challenge") or "second_highest_salary").strip().lower()
    active = _sanitize_challenge_for_client(get_sql_challenge(selected_id))
    return render_template(
        "sql_sandbox.html",
        challenges=[_sanitize_challenge_for_client(c) for c in challenges],
        active_challenge=active,
    )


@sql_sandbox_bp.route("/api/sql-sandbox/challenges", methods=["GET"])
def api_list_sql_challenges():
    challenges = load_sql_challenges()
    cid = (request.args.get("challenge_id") or "").strip().lower()
    if cid:
        try:
            ch = _sanitize_challenge_for_client(get_sql_challenge(cid))
            return jsonify({"success": True, "challenge": ch}), 200
        except SQLSandboxError as exc:
            return jsonify({"success": False, "message": exc.message}), exc.status_code
    return (
        jsonify(
            {
                "success": True,
                "challenges": [_sanitize_challenge_for_client(c) for c in challenges],
            }
        ),
        200,
    )


@sql_sandbox_bp.route("/api/sql-sandbox/run", methods=["POST"])
def api_run_sql_sandbox():
    payload = request.get_json(silent=True) or {}
    challenge_id = str(payload.get("challenge_id") or "second_highest_salary")
    user_sql = str(payload.get("sql") or "")

    try:
        result = execute_sql_challenge_submission(
            challenge_id=challenge_id,
            user_sql=user_sql,
        )
        return jsonify({"success": True, **result}), 200
    except SQLSandboxError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
