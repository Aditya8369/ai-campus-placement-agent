"""
Resume feature area routes & endpoints (#553, #2081).
Handles ATS resume builder, DOCX export, and anonymous per-section feedback endpoints.
"""

import logging
import re

from flask import Blueprint, Response, jsonify, render_template, request

from utils.database import get_analysis_by_id, get_recent_analyses
from utils.rate_limiter import rate_limit
from utils.resume_builder import (
    ResumeBuilderError,
    extract_builder_prefill_from_analysis,
    generate_single_column_docx,
)
from utils.section_feedback import SectionFeedbackError, record_anonymous_feedback
from utils.summarize_feedback import summarize_section_feedback

logger = logging.getLogger(__name__)

resume_bp = Blueprint("resume", __name__)


@resume_bp.route("/resume-builder", methods=["GET"])
def resume_builder_page():
    """Render the single-column ATS resume builder prefilled from an analysis record."""
    recent_analyses = get_recent_analyses(limit=15)
    requested_analysis_id = (request.args.get("analysis_id") or "").strip()

    target_record = None
    if requested_analysis_id:
        target_record = get_analysis_by_id(requested_analysis_id)
    elif recent_analyses:
        target_record = get_analysis_by_id(recent_analyses[0]["id"])

    prefill = extract_builder_prefill_from_analysis(target_record)
    return render_template(
        "resume_builder.html",
        prefill=prefill,
        recent_analyses=recent_analyses,
    )


@resume_bp.route("/api/resume-builder/export-docx", methods=["POST"])
def api_export_resume_docx():
    """Generate and download a single-column ATS-friendly DOCX resume."""
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        docx_bytes = generate_single_column_docx(payload)
    except ResumeBuilderError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code

    raw_name = (
        (payload.get("contact") or {}).get("full_name")
        if isinstance(payload.get("contact"), dict)
        else payload.get("full_name")
    ) or "Resume"
    safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(raw_name).strip()).strip("_") or "Resume"
    filename = f"{safe_slug}_ATS_Resume.docx"

    return Response(
        docx_bytes,
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@resume_bp.route("/api/feedback/section", methods=["POST"])
@rate_limit(scope="anonymous_section_feedback", is_api=True)
def api_submit_section_feedback():
    """
    Records anonymous thumbs-up / thumbs-down feedback for an individual report section.
    Accepts ONLY section_name, rating, and optional short reason; never stores
    resume text, analysis IDs, session IDs, or personal details.
    """
    payload = request.get_json(silent=True) or request.form.to_dict()
    try:
        stored = record_anonymous_feedback(
            section_name=payload.get("section_name", ""),
            rating=payload.get("rating", ""),
            reason=payload.get("reason", ""),
        )
        return (
            jsonify(
                {
                    "success": True,
                    "message": "Thank you! Your anonymous section rating was recorded.",
                    "feedback": stored,
                }
            ),
            201,
        )
    except SectionFeedbackError as exc:
        return jsonify({"success": False, "message": exc.message}), exc.status_code


@resume_bp.route("/api/feedback/summary", methods=["GET"])
def api_get_section_feedback_summary():
    """Return aggregated anonymous section feedback summary by optional prompt version."""
    prompt_version = request.args.get("prompt_version") or None
    summary = summarize_section_feedback(prompt_version=prompt_version)
    return jsonify({"success": True, "summary": summary}), 200


@resume_bp.route("/api/resume/import-google-doc", methods=["POST"])
def api_import_google_doc_resume():
    """Validates and fetches exported text or PDF/DOCX from a public Google Docs/Drive URL (#2218)."""
    from utils.google_docs_import_service import (
        GoogleDocsImportError,
        PrivateGoogleDocumentError,
        import_resume_from_google_url,
    )

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict() if request.form else {}

    share_url = (payload.get("url") or payload.get("google_doc_url") or "").strip()
    try:
        clean_text, display_filename = import_resume_from_google_url(share_url)
        return jsonify(
            {
                "success": True,
                "filename": display_filename,
                "char_count": len(clean_text),
                "word_count": len(clean_text.split()),
                "preview_text": clean_text[:600],
            }
        ), 200
    except PrivateGoogleDocumentError as p_err:
        return jsonify({"success": False, "is_private": True, "error": str(p_err)}), 403
    except GoogleDocsImportError as g_err:
        return jsonify({"success": False, "is_private": False, "error": str(g_err)}), 400
