import re
from flask import Blueprint, Response, jsonify, render_template, request

from utils.system_design_evaluator import (
    SystemDesignError,
    evaluate_design_scratchpad,
    export_design_blueprint_markdown,
    get_system_design_prompt,
    load_system_design_prompts,
)

system_design_bp = Blueprint("system_design", __name__)


@system_design_bp.route("/system-design", methods=["GET"])
def system_design_page():
    prompts = load_system_design_prompts()
    selected_id = (request.args.get("prompt") or "url_shortener").strip().lower()
    active_prompt = get_system_design_prompt(selected_id)
    return render_template(
        "system_design.html",
        prompts=prompts,
        active_prompt=active_prompt,
    )


@system_design_bp.route("/api/system-design/prompts", methods=["GET"])
def api_get_system_design_prompts():
    prompts = load_system_design_prompts()
    prompt_id = (request.args.get("prompt_id") or "").strip().lower()
    if prompt_id:
        try:
            item = get_system_design_prompt(prompt_id)
            return jsonify({"success": True, "prompt": item}), 200
        except SystemDesignError as exc:
            return jsonify({"success": False, "message": exc.message}), exc.status_code
    return jsonify({"success": True, "prompts": prompts}), 200


@system_design_bp.route("/api/system-design/evaluate", methods=["POST"])
def api_evaluate_system_design():
    payload = request.get_json(silent=True) or {}
    prompt_id = payload.get("prompt_id") or "url_shortener"
    sections = payload.get("sections") or {}
    checked_ids = payload.get("checked_rubric_ids") or []

    try:
        evaluation = evaluate_design_scratchpad(
            prompt_id=prompt_id,
            scratchpad_sections=sections,
            checked_rubric_ids=checked_ids,
        )
        return jsonify({"success": True, "evaluation": evaluation}), 200
    except SystemDesignError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@system_design_bp.route("/api/system-design/export.md", methods=["POST"])
def api_export_system_design_markdown():
    payload = request.get_json(silent=True) or {}
    prompt_id = payload.get("prompt_id") or "url_shortener"
    sections = payload.get("sections") or {}
    checked_ids = payload.get("checked_rubric_ids") or []

    try:
        prompt = get_system_design_prompt(prompt_id)
        evaluation = evaluate_design_scratchpad(
            prompt_id=prompt_id,
            scratchpad_sections=sections,
            checked_rubric_ids=checked_ids,
        )
        md_content = export_design_blueprint_markdown(evaluation=evaluation, prompt=prompt)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", prompt["id"]).strip("_") or "System_Design"
        return Response(
            md_content,
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}_Blueprint.md"'
            },
        )
    except SystemDesignError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
