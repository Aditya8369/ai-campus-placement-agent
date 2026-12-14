import uuid
from flask import Blueprint, Response, jsonify, render_template, request, session

from utils.document_checklist_store import (
    DocumentVaultError,
    add_custom_document_item,
    delete_document_item,
    get_document_vault_summary,
    render_printable_document_checklist_markdown,
    update_document_item_status,
)

document_vault_bp = Blueprint("document_vault", __name__)


def _resolve_vault_user_id() -> str:
    if session.get("user_id"):
        return str(session["user_id"])
    uid = f"user-{uuid.uuid4().hex[:12]}"
    session["user_id"] = uid
    return uid


@document_vault_bp.route("/document-vault", methods=["GET"])
def document_vault_page():
    user_id = _resolve_vault_user_id()
    vault = get_document_vault_summary(user_id=user_id)
    return render_template("document_vault.html", vault=vault)


@document_vault_bp.route("/api/document-vault/items", methods=["GET"])
def api_list_document_vault_items():
    user_id = _resolve_vault_user_id()
    category = request.args.get("category", "all")
    status = request.args.get("status", "all")
    try:
        vault = get_document_vault_summary(
            user_id=user_id,
            category_filter=category,
            status_filter=status,
        )
        return jsonify({"success": True, **vault}), 200
    except DocumentVaultError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@document_vault_bp.route("/api/document-vault/items", methods=["POST"])
def api_add_document_vault_item():
    user_id = _resolve_vault_user_id()
    payload = request.get_json(silent=True) or {}
    try:
        created = add_custom_document_item(user_id=user_id, payload=payload)
        vault = get_document_vault_summary(user_id=user_id)
        return jsonify({"success": True, "item": created, "summary": vault["summary"]}), 201
    except DocumentVaultError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@document_vault_bp.route("/api/document-vault/items/<item_id>", methods=["PATCH", "PUT"])
def api_update_document_vault_item(item_id: str):
    user_id = _resolve_vault_user_id()
    payload = request.get_json(silent=True) or {}
    new_status = str(payload.get("status") or "")
    try:
        updated = update_document_item_status(
            user_id=user_id,
            item_id=item_id,
            new_status=new_status,
        )
        vault = get_document_vault_summary(user_id=user_id)
        return jsonify({"success": True, "item": updated, "summary": vault["summary"]}), 200
    except DocumentVaultError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@document_vault_bp.route("/api/document-vault/items/<item_id>", methods=["DELETE"])
def api_delete_document_vault_item(item_id: str):
    user_id = _resolve_vault_user_id()
    deleted = delete_document_item(user_id=user_id, item_id=item_id)
    if not deleted:
        return jsonify({"success": False, "message": "Document item not found."}), 404
    vault = get_document_vault_summary(user_id=user_id)
    return jsonify({"success": True, "summary": vault["summary"]}), 200


@document_vault_bp.route("/api/document-vault/export.md", methods=["GET"])
def api_export_document_vault_markdown():
    user_id = _resolve_vault_user_id()
    vault = get_document_vault_summary(user_id=user_id)
    md_text = render_printable_document_checklist_markdown(vault)
    return Response(
        md_text,
        mimetype="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="campus_placement_document_checklist.md"'
        },
    )
