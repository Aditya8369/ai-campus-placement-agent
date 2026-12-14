import re
from flask import Blueprint, Response, jsonify, render_template, request

from utils.drive_notice_engine import (
    DRIVE_TYPES,
    DriveNoticeError,
    generate_multi_channel_drive_notices,
)

drive_notice_bp = Blueprint("drive_notice", __name__)


@drive_notice_bp.route("/drive-notice", methods=["GET"])
def drive_notice_page():
    return render_template("drive_notice.html", drive_types=DRIVE_TYPES)


@drive_notice_bp.route("/api/drive-notice/format", methods=["POST"])
def api_format_drive_notice():
    payload = request.get_json(silent=True) or {}
    try:
        formatted = generate_multi_channel_drive_notices(payload)
        return jsonify({"success": True, "notice": formatted}), 200
    except DriveNoticeError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@drive_notice_bp.route("/api/drive-notice/export.md", methods=["POST"])
def api_export_drive_notice_markdown():
    payload = request.get_json(silent=True) or {}
    try:
        formatted = generate_multi_channel_drive_notices(payload)
        slug = (
            re.sub(r"[^A-Za-z0-9_-]+", "_", formatted["company_name"]).strip("_")
            or "Campus_Drive"
        )
        return Response(
            formatted["markdown_export"],
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{slug}_Drive_Notice.md"'
            },
        )
    except DriveNoticeError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code
