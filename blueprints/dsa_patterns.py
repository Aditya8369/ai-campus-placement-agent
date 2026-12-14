from flask import Blueprint, jsonify, render_template, request

from utils.dsa_pattern_engine import (
    DSAPatternError,
    generate_cue_identification_drill,
    grade_cue_identification_drill,
    lookup_complexity_for_constraint,
    search_dsa_patterns,
)

dsa_patterns_bp = Blueprint("dsa_patterns", __name__)


@dsa_patterns_bp.route("/dsa-patterns", methods=["GET"])
def dsa_patterns_page():
    catalog = search_dsa_patterns()
    default_lookup = lookup_complexity_for_constraint(100000)
    initial_drill = generate_cue_identification_drill(num_questions=5)
    return render_template(
        "dsa_patterns.html",
        catalog=catalog,
        default_lookup=default_lookup,
        initial_drill=initial_drill,
    )


@dsa_patterns_bp.route("/api/dsa-patterns", methods=["GET"])
def api_search_dsa_patterns():
    q = request.args.get("q", "")
    catalog = search_dsa_patterns(search_query=q)
    return jsonify({"success": True, **catalog}), 200


@dsa_patterns_bp.route("/api/dsa-patterns/complexity-lookup", methods=["POST"])
def api_dsa_complexity_lookup():
    payload = request.get_json(silent=True) or {}
    n_val = payload.get("n", 100000)
    try:
        result = lookup_complexity_for_constraint(n_val)
        return jsonify({"success": True, **result}), 200
    except DSAPatternError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@dsa_patterns_bp.route("/api/dsa-patterns/drill", methods=["GET"])
def api_get_dsa_cue_drill():
    try:
        count = int(request.args.get("count", 5))
    except ValueError:
        count = 5
    drill = generate_cue_identification_drill(num_questions=count)
    return jsonify({"success": True, **drill}), 200


@dsa_patterns_bp.route("/api/dsa-patterns/drill/grade", methods=["POST"])
def api_grade_dsa_cue_drill():
    payload = request.get_json(silent=True) or {}
    submissions = payload.get("answers") or []
    try:
        graded = grade_cue_identification_drill(submissions=submissions)
        return jsonify({"success": True, **graded}), 200
    except DSAPatternError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
