import re
import uuid
from datetime import date
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.ppt_notes_store import (
    PPT_STRUCTURED_BLOCKS,
    PPTNotesStoreError,
    create_ppt_note,
    delete_ppt_note,
    get_ppt_note_by_id,
    list_ppt_notes,
    render_ppt_notes_markdown,
    update_ppt_note,
)

ppt_notes_bp = Blueprint("ppt_notes", __name__)


def _resolve_ppt_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@ppt_notes_bp.route("/ppt-notes", methods=["GET"])
def ppt_notes_page():
    user_id = _resolve_ppt_user_id()
    notes = list_ppt_notes(user_id=user_id)
    return render_template(
        "ppt_notes.html",
        notes=notes,
        blocks=PPT_STRUCTURED_BLOCKS,
        today_iso=date.today().isoformat(),
    )


@ppt_notes_bp.route("/api/ppt-notes", methods=["GET"])
def api_list_ppt_notes():
    user_id = _resolve_ppt_user_id()
    query = request.args.get("q", "")
    notes = list_ppt_notes(user_id=user_id, search_query=query)
    return jsonify({"success": True, "count": len(notes), "notes": notes}), 200


@ppt_notes_bp.route("/api/ppt-notes", methods=["POST"])
def api_create_ppt_note():
    user_id = _resolve_ppt_user_id()
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        created = create_ppt_note(user_id=user_id, payload=payload)
        return jsonify({"success": True, "note": created}), 201
    except PPTNotesStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@ppt_notes_bp.route("/api/ppt-notes/<note_id>", methods=["PATCH", "PUT"])
def api_update_ppt_note(note_id: str):
    user_id = _resolve_ppt_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        updated = update_ppt_note(user_id=user_id, note_id=note_id, updates=payload)
        return jsonify({"success": True, "note": updated}), 200
    except PPTNotesStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@ppt_notes_bp.route("/api/ppt-notes/<note_id>", methods=["DELETE"])
def api_delete_ppt_note(note_id: str):
    user_id = _resolve_ppt_user_id()
    deleted = delete_ppt_note(user_id=user_id, note_id=note_id)
    if not deleted:
        return jsonify({"success": False, "message": "PPT note not found."}), 404
    return jsonify({"success": True}), 200


@ppt_notes_bp.route("/api/ppt-notes/export.md", methods=["GET"])
def api_export_ppt_notes_markdown():
    user_id = _resolve_ppt_user_id()
    note_id = (request.args.get("note_id") or "").strip()
    search_q = (request.args.get("q") or "").strip()

    try:
        if note_id:
            note = get_ppt_note_by_id(user_id=user_id, note_id=note_id)
            md_text = render_ppt_notes_markdown(
                notes=[note],
                single_company_title=note["company_name"],
            )
            slug = re.sub(r"[^A-Za-z0-9_-]+", "_", note["company_name"]).strip("_") or "Company"
            filename = f"{slug}_PPT_Notes.md"
        else:
            notes = list_ppt_notes(user_id=user_id, search_query=search_q)
            md_text = render_ppt_notes_markdown(notes=notes)
            filename = "company_ppt_notes_notebook.md"

        return Response(
            md_text,
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
            },
        )
    except PPTNotesStoreError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
