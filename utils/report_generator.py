import os
import html
import logging
from typing import Any, Optional, Dict, List
from utils.lazy_loader import lazy_import
from utils.output_localization import (
    DEFAULT_OUTPUT_LOCALE,
    output_text,
    resolve_output_locale,
)

_LAZY_REPORT_ATTRS = {
    "normalize_report_customization": ("utils.analysis_export_service", "normalize_report_customization"),
    "letter": ("reportlab.lib.pagesizes", "letter"),
    "colors": ("reportlab.lib.colors", None),
    "TA_CENTER": ("reportlab.lib.enums", "TA_CENTER"),
    "ParagraphStyle": ("reportlab.lib.styles", "ParagraphStyle"),
    "getSampleStyleSheet": ("reportlab.lib.styles", "getSampleStyleSheet"),
    "KeepTogether": ("reportlab.platypus", "KeepTogether"),
    "PageBreak": ("reportlab.platypus", "PageBreak"),
    "Paragraph": ("reportlab.platypus", "Paragraph"),
    "SimpleDocTemplate": ("reportlab.platypus", "SimpleDocTemplate"),
    "Spacer": ("reportlab.platypus", "Spacer"),
    "Table": ("reportlab.platypus", "Table"),
    "TableStyle": ("reportlab.platypus", "TableStyle"),
    "AccessibleDocTemplate": ("utils.pdf_accessibility", "AccessibleDocTemplate"),
}


def __getattr__(name: str) -> Any:
    if name in _LAZY_REPORT_ATTRS:
        mod_path, attr = _LAZY_REPORT_ATTRS[name]
        obj = lazy_import(mod_path, attr)
        globals()[name] = obj
        return obj
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _ensure_report_deps() -> None:
    """Populate lazy ReportLab and export dependencies into module globals on demand."""
    for name, (mod_path, attr) in _LAZY_REPORT_ATTRS.items():
        if name not in globals():
            globals()[name] = lazy_import(mod_path, attr)

logger = logging.getLogger(__name__)

# ==============================================================================
# REPORT GENERATION ERROR RECOVERY SYSTEM (#202)
# ==============================================================================

class ReportGenerationError(Exception):
    """
    Diagnostic exception raised when report rendering or data pipeline fails.
    Carries the operational stage and root cause exception for targeted recovery.
    """
    def __init__(self, message: str, stage: str = "initialization", cause: Exception = None):
        super().__init__(message)
        self.message = message
        self.stage = stage
        self.cause = cause


def sanitize_report_data(raw_data: Any) -> dict:
    """
    Validates, normalizes, and sanitizes input data dictionaries before PDF generation.
    Recovers from None, non-dict types, missing keys, or corrupt inner fields (#202).
    Ensures safe integer scores, safe strings, and properly initialized nested lists/dicts.
    """
    if not isinstance(raw_data, dict):
        logger.warning(
            "Sanitizing report data: received non-dict input (%s). Initializing empty schema fallback.",
            type(raw_data).__name__
        )
        raw_data = {}

    data = dict(raw_data)

    # Normalize top-level strings
    data["company_name"] = str(data.get("company_name") or "General Placement Preparation").strip()
    data["resume_filename"] = str(data.get("resume_filename") or "Candidate Resume").strip()
    data["analysis_id"] = str(data.get("analysis_id") or data.get("id") or "analysis_summary").strip()

    from utils.analysis_provenance import extract_result_provenance

    provenance = extract_result_provenance(data)
    data["generated_at"] = provenance["generated_at"]
    data["model_name"] = provenance["model_name"]
    data["created_at"] = provenance["generated_at"]

    # Normalize nested results structure
    results = data.get("results")
    if not isinstance(results, dict):
        results = {}

    resume_analysis = results.get("resume_analysis")
    if not isinstance(resume_analysis, dict):
        resume_analysis = {}

    job_match = results.get("job_match")
    if not isinstance(job_match, dict):
        job_match = {}

    # Validate numbers
    try:
        data["ats_score"] = int(data.get("ats_score") or resume_analysis.get("ats_score", 0))
    except (ValueError, TypeError):
        data["ats_score"] = 0

    try:
        data["match_percentage"] = int(data.get("match_percentage") or job_match.get("match_percentage", 0))
    except (ValueError, TypeError):
        data["match_percentage"] = 0

    # Ensure list fields are valid lists
    if not isinstance(results.get("skill_gap"), list):
        results["skill_gap"] = []
    if not isinstance(results.get("study_plan"), list):
        results["study_plan"] = []
    if not isinstance(job_match.get("matched_skills"), list):
        job_match["matched_skills"] = []
    if not isinstance(job_match.get("missing_skills"), list):
        job_match["missing_skills"] = []

    results["resume_analysis"] = resume_analysis
    results["job_match"] = job_match
    data["results"] = results
    return data


def generate_fallback_pdf_report(
    error_message: str,
    output_path: str,
    report_type: str = "Placement Preparation Report"
) -> str:
    """
    Generates a graceful, readable fallback PDF document when unexpected system or rendering errors occur (#202).
    Guarantees students receive a clean notification report rather than a broken page or 500 crash.
    """
    try:
        _ensure_report_deps()
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        doc = AccessibleDocTemplate(
            output_path,
            title=f"{report_type} - Recovery Notice",
            author="AI Campus Placement Agent",
            subject="Placement Report Recovery Notice",
            lang="en-US",
            pagesize=letter,
            rightMargin=54,
            leftMargin=54,
            topMargin=54,
            bottomMargin=54
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "FallbackTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=colors.HexColor("#d93025"),
            alignment=TA_CENTER
        )
        subtitle_style = ParagraphStyle(
            "FallbackSub",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=16,
            textColor=colors.HexColor("#5f6368"),
            alignment=TA_CENTER
        )
        body_style = ParagraphStyle(
            "FallbackBody",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=15,
            textColor=colors.HexColor("#202124")
        )

        story = [
            Spacer(1, 40),
            Paragraph("AI CAMPUS PLACEMENT AGENT", subtitle_style),
            Spacer(1, 10),
            Paragraph("Notice: Report Generation Recovery", title_style),
            Spacer(1, 15),
            Paragraph(
                f"An unexpected issue occurred while rendering your detailed <b>{escape_xml(report_type)}</b>.",
                subtitle_style
            ),
            Spacer(1, 25),
            Table([
                [Paragraph("<b>Status:</b> Safe Error Recovery Active", body_style)],
                [Paragraph(f"<b>Diagnostic Detail:</b> {escape_xml(error_message)}", body_style)],
                [Paragraph("<b>Recommended Action:</b> Please revisit the dashboard and re-trigger export, or contact campus platform support if the issue persists.", body_style)],
            ], colWidths=[480], style=[
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef7e0")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#f9ab00")),
                ("PADDING", (0, 0), (-1, -1), 12),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
            ]),
            Spacer(1, 40),
            Paragraph("Generated by automated safety watchdog &bull; AI Campus Placement Agent", subtitle_style)
        ]
        doc.build(story)
        logger.info("Successfully generated fallback recovery PDF at: %s", output_path)
        return output_path
    except Exception as fallback_err:
        logger.critical(f"Critical failure inside generate_fallback_pdf_report: {fallback_err}")
        with open(output_path, "wb") as f:
            f.write(
                b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj "
                b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<<>>>>endobj\nxref\n0 4\n0000000000 65535 f \n"
                b"0000000009 00000 n \n0000000052 00000 n \n0000000101 00000 n \ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n178\n%%EOF\n"
            )
        return output_path


def safe_generate_report_with_recovery(
    generator_func,
    data: Any,
    output_path: str,
    report_type: str = "Placement Report",
    **generator_kwargs
) -> str:
    """
    Executes a report generator with automatic pre-validation and graceful error recovery (#202).
    Catches rendering faults, file locks, or missing keys and generates a clean recovery document.
    """
    try:
        sanitized_data = sanitize_report_data(data)
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        return generator_func(sanitized_data, output_path, **generator_kwargs)
    except Exception as primary_err:
        logger.error(f"Primary report generation for {report_type} failed: {primary_err}. Initiating safe fallback recovery.")
        return generate_fallback_pdf_report(
            error_message=str(primary_err),
            output_path=output_path,
            report_type=report_type
        )
    except Exception as primary_err:
        return generate_fallback_pdf_report(str(primary_err), output_path, report_type)


def escape_xml(value: Any) -> str:
    """
    Safely escapes text for ReportLab XML/HTML parsing while handling non-strings.
    Prevents ExpatError crashes on special characters like '&', '<', '>'.
    """
    if value is None:
        return ""
    return html.escape(str(value), quote=False)

def generate_pdf_report(
    analysis_data: dict,
    output_path: str,
    language: str = DEFAULT_OUTPUT_LOCALE,
    customization: Optional[dict] = None,
) -> str:
    analysis_data = sanitize_report_data(analysis_data)
    """
    Generates a beautifully structured PDF placement readiness report.
    Converts metrics, skill gap, conflict advisories, and roadmap into a professional printable PDF.
    Supports candidate name, target role, and selectable sections customization (#761).
    """
    try:
        _ensure_report_deps()
        custom_cfg = normalize_report_customization(customization)
        locale, used_fallback = resolve_output_locale(language)
        t = lambda key: output_text(key, locale)
        logger.info("Generating PDF report at: %s", output_path)

        company_label = str(analysis_data.get("company_name") or "Target Company").strip()
        doc = AccessibleDocTemplate(
            output_path,
            title=f"{t('report_title')} - {company_label}",
            author="AI Campus Placement Agent",
            subject="Placement Readiness Analysis & Preparation Roadmap",
            lang=locale,
            pagesize=letter,
            rightMargin=54,
            leftMargin=54,
            topMargin=54,
            bottomMargin=54,
        )

        styles = getSampleStyleSheet()

        # Color palette definition matching the existing blue-and-white style.
        primary_blue = colors.HexColor("#1a73e8")
        accent_light_blue = colors.HexColor("#e8f0fe")
        dark_text_color = colors.HexColor("#202124")
        light_grey_bg = colors.HexColor("#f8f9fa")
        border_grey = colors.HexColor("#dadce0")
        warning_amber = colors.HexColor("#d93025")

        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=28,
            textColor=primary_blue,
            alignment=TA_CENTER,
        )

        subtitle_style = ParagraphStyle(
            "ReportSubtitle",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#5f6368"),
            alignment=TA_CENTER,
        )

        h1_style = ParagraphStyle(
            "SectionH1",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=20,
            textColor=primary_blue,
            spaceBefore=14,
            spaceAfter=8,
            keepWithNext=True,
        )

        h2_style = ParagraphStyle(
            "SectionH2",
            parent=styles["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=15,
            textColor=dark_text_color,
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        )

        body_style = ParagraphStyle(
            "ReportBody",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=dark_text_color,
        )

        bullet_style = ParagraphStyle(
            "ReportBullet",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=dark_text_color,
            leftIndent=15,
            firstLineIndent=-10,
        )

        table_hdr_style = ParagraphStyle(
            "TableHdr",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11.5,
            textColor=colors.white,
        )

        table_body_style = ParagraphStyle(
            "TableBody",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=dark_text_color,
        )

        story = []

        # Cover section
        story.append(Spacer(1, 30))
        story.append(Paragraph(t("report_title"), title_style))
        story.append(Spacer(1, 10))
        target_company = escape_xml(analysis_data.get('company_name', 'Target Company'))
        story.append(Paragraph(f"{t('report_subtitle')} {target_company}", subtitle_style))
        raw_pkg = analysis_data.get("typical_ctc_range") or (analysis_data.get("results") or {}).get("typical_ctc_range")
        if raw_pkg:
            from utils.formatters import format_package_range

            story.append(Paragraph(f"<b>Typical CTC:</b> {escape_xml(format_package_range(raw_pkg))}", subtitle_style))
        if custom_cfg.get("student_name"):
            story.append(Paragraph(f"<b>Candidate:</b> {escape_xml(custom_cfg['student_name'])}", subtitle_style))
        if custom_cfg.get("target_role"):
            story.append(Paragraph(f"<b>Target Role:</b> {escape_xml(custom_cfg['target_role'])}", subtitle_style))

        prov_date = escape_xml(analysis_data.get("generated_at") or analysis_data.get("created_at") or "Unknown")
        prov_model = escape_xml(analysis_data.get("model_name") or "Unknown")
        story.append(
            Paragraph(
                f"<b>Generated Date:</b> {prov_date} &bull; <b>Model:</b> {prov_model}",
                subtitle_style,
            )
        )

        # Preserve original contact details from local storage in the local PDF report body (#1507)
        if not custom_cfg.get("redact_pii"):
            try:
                from utils.pii_redactor import extract_original_contact_details

                orig_contacts = extract_original_contact_details(analysis_data)
                if orig_contacts.get("emails"):
                    story.append(Paragraph(f"<b>Email:</b> {escape_xml(', '.join(orig_contacts['emails'][:2]))}", subtitle_style))
                if orig_contacts.get("phones"):
                    story.append(Paragraph(f"<b>Phone:</b> {escape_xml(', '.join(orig_contacts['phones'][:2]))}", subtitle_style))
                if orig_contacts.get("addresses"):
                    story.append(Paragraph(f"<b>Address:</b> {escape_xml(orig_contacts['addresses'][0])}", subtitle_style))
            except Exception:
                pass
        story.append(Paragraph(
            t("language_fallback") if used_fallback else t("language_notice"),
            subtitle_style,
        ))
        from utils.ai_disclaimer_service import (
            LIMITATIONS_SHORT_NOTICE,
            build_report_problem_issue_url,
        )

        report_issue_url = build_report_problem_issue_url(
            page_name="pdf_report",
            company_name=analysis_data.get("company_name"),
            target_role=custom_cfg.get("target_role"),
            analysis_id=analysis_data.get("analysis_id"),
        )
        story.append(Spacer(1, 8))
        story.append(
            Paragraph(
                f"<b>{escape_xml(LIMITATIONS_SHORT_NOTICE)}</b> "
                'See <u>/limitations</u> for score meanings and failure cases, or '
                f'<a href="{escape_xml(report_issue_url)}" color="#155eef">Report a problem</a> '
                "(never include private resume content).",
                subtitle_style,
            )
        )
        story.append(Spacer(1, 20))

        # Modular Section Block Builders
        resume_analysis = analysis_data.get("results", {}).get("resume_analysis", {})
        job_match = analysis_data.get("results", {}).get("job_match", {})

        def build_scores_block():
            b_story = []
            ats_score = escape_xml(resume_analysis.get('ats_score', 'N/A'))
            match_pct = escape_xml(job_match.get('match_percentage', 'N/A'))
            metrics_grid_data = [
                [
                    Paragraph(f"<b>{t('ats_score')}:</b>", body_style),
                    Paragraph(f"<b>{ats_score}/100</b>", body_style),
                    Paragraph(f"<b>{t('job_match_score')}:</b>", body_style),
                    Paragraph(f"<b>{match_pct}%</b>", body_style)
                ]
            ]
            metrics_table = Table(metrics_grid_data, colWidths=[100, 100, 120, 100])
            metrics_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), accent_light_blue),
                        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("PADDING", (0, 0), (-1, -1), 10),
                        ("BOX", (0, 0), (-1, -1), 1.5, primary_blue),
                        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#b0d4ff")),
                    ]
                )
            )
            b_story.append(metrics_table)
            b_story.append(Spacer(1, 25))
            return b_story

        def build_summary_block():
            b_story = []
            b_story.append(Paragraph(t("executive_summary"), h1_style))
            summary_text = escape_xml(resume_analysis.get("summary", t("no_summary")))
            b_story.append(Paragraph(summary_text, body_style))
            b_story.append(Spacer(1, 15))
            return b_story

        def build_recommendation_block():
            b_story = []
            b_story.append(Paragraph(t("overall_recommendation"), h1_style))
            rec_text = escape_xml(
                analysis_data.get("results", {}).get("overall_recommendation_summary")
                or resume_analysis.get("overall_recommendation")
                or "Overall campus placement analysis successfully compiled."
            )
            b_story.append(Paragraph(rec_text, body_style))
            b_story.append(Spacer(1, 15))

            conflicts = analysis_data.get("results", {}).get("conflicts", [])
            if conflicts:
                b_story.append(Paragraph("Placement Advisory: Contradictions Detected", h1_style))
                b_story.append(Paragraph(
                    "Our automated verification flagged conflicting recommendations between the job match analysis and the skill gap roadmap. Review the following items before finalizing your preparation plan:",
                    body_style
                ))
                b_story.append(Spacer(1, 6))
                for c in conflicts:
                    skill_name = escape_xml(c.get("skill", "Unknown"))
                    rule_desc = escape_xml(c.get("rule_description", "Potential contradiction in skill classification."))
                    conflict_type = escape_xml(c.get("conflict_type", "Advisory"))
                    b_story.append(Paragraph(f"&bull; <b>[{conflict_type}]</b> Skill: <i>{skill_name}</i> &mdash; {rule_desc}", bullet_style))
                b_story.append(Spacer(1, 15))
            return b_story

        def build_resume_analysis_block():
            b_story = []
            b_story.append(Paragraph(t("resume_details"), h1_style))
            b_story.append(Paragraph(t("strengths"), h2_style))
            strengths = resume_analysis.get("strengths", [])
            if strengths:
                for strength in strengths:
                    b_story.append(Paragraph(f"&bull; {escape_xml(strength)}", bullet_style))
            else:
                b_story.append(Paragraph(t("no_strengths"), body_style))
            b_story.append(Spacer(1, 10))

            b_story.append(Paragraph(t("weaknesses"), h2_style))
            weaknesses = resume_analysis.get("weaknesses", [])
            if weaknesses:
                for weakness in weaknesses:
                    b_story.append(Paragraph(f"&bull; {escape_xml(weakness)}", bullet_style))
            else:
                b_story.append(Paragraph(t("no_weaknesses"), body_style))
            b_story.append(Spacer(1, 10))

            b_story.append(Paragraph(t("grammar_formatting"), h2_style))
            all_suggs = resume_analysis.get("grammar_suggestions", []) + resume_analysis.get("formatting_suggestions", [])
            if all_suggs:
                for suggestion in all_suggs:
                    b_story.append(Paragraph(f"&bull; {escape_xml(suggestion)}", bullet_style))
            else:
                b_story.append(Paragraph(t("no_suggestions"), body_style))
            b_story.append(Spacer(1, 15))
            return b_story

        def build_adjustments_block():
            b_story = []
            b_story.append(Paragraph(t("job_adjustments"), h1_style))
            changes = job_match.get("top_5_resume_changes", [])
            if changes:
                for idx, change in enumerate(changes, 1):
                    b_story.append(Paragraph(f"<b>{idx}.</b> {escape_xml(change)}", bullet_style))
            else:
                b_story.append(Paragraph(t("no_adjustments"), body_style))
            b_story.append(Spacer(1, 15))
            return b_story

        def build_skill_gaps_block():
            b_story = []
            b_story.append(Paragraph(t("skill_gap"), h1_style))
            b_story.append(Paragraph(t("skill_gap_intro"), body_style))
            b_story.append(Spacer(1, 10))

            results = analysis_data.get("results", {})
            skill_gaps = results.get("skill_gap", [])
            if skill_gaps:
                gap_table_data = [
                    [
                        Paragraph(t("skill"), table_hdr_style),
                        Paragraph(t("importance"), table_hdr_style),
                        Paragraph(t("estimated_time"), table_hdr_style),
                        Paragraph(t("learning_resource"), table_hdr_style),
                        Paragraph(t("priority"), table_hdr_style),
                    ]
                ]

                for gap in skill_gaps:
                    res_esc = escape_xml(gap.get('learning_resource', 'N/A'))
                    proj_esc = escape_xml(gap.get('project_suggestion', 'N/A'))
                    description_str = f"<b>Resource:</b> {res_esc}<br/><b>Project:</b> {proj_esc}"
                    gap_table_data.append([
                        Paragraph(escape_xml(gap.get("skill", "N/A")), table_body_style),
                        Paragraph(escape_xml(gap.get("importance", "N/A")), table_body_style),
                        Paragraph(escape_xml(gap.get("learning_time", "N/A")), table_body_style),
                        Paragraph(description_str, table_body_style),
                        Paragraph(escape_xml(gap.get("priority", "N/A")), table_body_style)
                    ])

                gap_table = Table(gap_table_data, colWidths=[90, 65, 65, 220, 64])
                gap_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), primary_blue),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("PADDING", (0, 0), (-1, -1), 8),
                            ("GRID", (0, 0), (-1, -1), 0.5, border_grey),
                            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_grey_bg]),
                        ]
                    )
                )
                b_story.append(gap_table)
            else:
                b_story.append(Paragraph(t("no_skill_gaps"), body_style))
            b_story.append(Spacer(1, 15))
            return b_story

        def build_interview_tips_block():
            b_story = []
            b_story.append(Paragraph("Interview Tips & Preparation Guidance", h1_style))
            results = analysis_data.get("results", {})
            interview_q = results.get("interview_questions") or []
            if isinstance(interview_q, dict):
                all_q = []
                for cat, q_l in interview_q.items():
                    if isinstance(q_l, list):
                        all_q.extend([f"[{cat.capitalize()}] {q}" for q in q_l if q])
                interview_q = all_q
            b_story.append(Paragraph("<b>Preparation Guidance:</b>", h2_style))
            b_story.append(Paragraph("&bull; Structure behavioral responses using the STAR method (Situation, Task, Action, Result).", bullet_style))
            b_story.append(Paragraph("&bull; State time and space complexity upfront before writing algorithmic solutions.", bullet_style))
            b_story.append(Paragraph("&bull; Ask clarifying questions regarding edge cases and constraints.", bullet_style))
            if interview_q:
                b_story.append(Spacer(1, 8))
                b_story.append(Paragraph("<b>Tailored Interview Questions:</b>", h2_style))
                for q in interview_q[:6]:
                    b_story.append(Paragraph(f"&bull; {escape_xml(q)}", bullet_style))
            b_story.append(Spacer(1, 15))
            return b_story

        def build_roadmap_block():
            b_story = []
            b_story.append(Paragraph(t("learning_roadmap"), h1_style))
            b_story.append(Paragraph(t("learning_roadmap_intro"), body_style))
            b_story.append(Spacer(1, 10))

            roadmap_list = analysis_data.get("results", {}).get("learning_roadmap", [])
            for w in roadmap_list:
                week_title = escape_xml(w.get('week', 'Week X'))
                hours = escape_xml(w.get('estimated_hours', 10))
                topics = ", ".join(escape_xml(topic) for topic in w.get('topics', [])) or t("none")
                coding = ", ".join(escape_xml(c) for c in w.get('coding_practice', [])) or t("none")
                projects = ", ".join(escape_xml(p) for p in w.get('mini_projects', [])) or t("none")
                revision = ", ".join(escape_xml(r) for r in w.get('revision_tasks', [])) or t("none")

                w_story = [
                    Paragraph(f"<b>{week_title}</b> ({hours} Hours)", h2_style),
                    Paragraph(f"<b>{t('topics')}:</b> {topics}", body_style),
                    Paragraph(f"<b>{t('coding_practice')}:</b> {coding}", body_style),
                    Paragraph(f"<b>{t('mini_project')}:</b> {projects}", body_style),
                    Paragraph(f"<b>{t('interview_questions')}:</b>", body_style)
                ]
                for iq in w.get("interview_questions", []):
                    w_story.append(Paragraph(f"  &bull; {escape_xml(iq)}", bullet_style))
                w_story.append(Paragraph(f"<b>{t('revision_tasks')}:</b> {revision}", body_style))
                w_story.append(Spacer(1, 12))

                b_story.append(KeepTogether(w_story))
            return b_story

        # Assemble the Story
        if not custom_cfg["is_customized"]:
            story.extend(build_scores_block())
            story.extend(build_summary_block())
            story.extend(build_recommendation_block())
            story.append(PageBreak())
            story.extend(build_resume_analysis_block())
            story.extend(build_adjustments_block())
            story.append(PageBreak())
            story.extend(build_skill_gaps_block())
            story.append(PageBreak())
            story.extend(build_roadmap_block())
        else:
            builder_map = {
                "scores": build_scores_block,
                "summary": build_summary_block,
                "overall_recommendation": build_recommendation_block,
                "resume_analysis": build_resume_analysis_block,
                "job_adjustments": build_adjustments_block,
                "skill_gaps": build_skill_gaps_block,
                "interview_tips": build_interview_tips_block,
                "learning_roadmap": build_roadmap_block,
            }
            included_set = set(custom_cfg["included_sections"])
            added = 0
            for sec in custom_cfg["section_order"]:
                if sec in included_set and sec in builder_map:
                    sec_story = builder_map[sec]()
                    if sec_story:
                        if added > 0:
                            story.append(PageBreak())
                        story.extend(sec_story)
                        added += 1

        story.append(Spacer(1, 14))
        story.append(
            Paragraph(
                f"<i>{escape_xml(LIMITATIONS_SHORT_NOTICE)} Learn more at /limitations.</i>",
                body_style,
            )
        )

        doc.build(story)
        logger.info("PDF report compiled successfully.")
        return output_path

    except Exception as e:
        logger.error("Error compiling PDF report using ReportLab: %s", str(e))
        raise RuntimeError(f"ReportLab failure: {e}") from e


def generate_certificate_pdf(analysis_data: dict, output_path: str) -> str:
    analysis_data = sanitize_report_data(analysis_data)
    """
    Generates a formal, printable PDF Certificate of Placement Readiness using ReportLab.
    Includes certificate borders, candidate filename, target company name, ATS and Job Match scores,
    and verification metadata.
    """
    try:
        _ensure_report_deps()
        logger.info("Generating Placement Readiness Certificate PDF at: %s", output_path)

        cert_company = str(analysis_data.get("company_name") or "Target Company").strip()
        doc = AccessibleDocTemplate(
            output_path,
            title=f"Placement Readiness Certificate - {cert_company}",
            author="AI Campus Placement Agent",
            subject="Verified Placement Readiness Certificate",
            lang="en-US",
            pagesize=letter,
            rightMargin=40,
            leftMargin=40,
            topMargin=40,
            bottomMargin=40,
        )

        styles = getSampleStyleSheet()

        cert_title_style = ParagraphStyle(
            "CertTitle",
            parent=styles["Heading1"],
            fontSize=24,
            leading=28,
            textColor=colors.HexColor("#1a73e8"),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=6,
        )

        cert_subtitle_style = ParagraphStyle(
            "CertSubtitle",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#5f6368"),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=15,
        )

        cert_body_style = ParagraphStyle(
            "CertBody",
            parent=styles["Normal"],
            fontSize=12,
            leading=18,
            textColor=colors.HexColor("#202124"),
            alignment=TA_CENTER,
            fontName="Helvetica",
            spaceAfter=10,
        )

        cert_candidate_style = ParagraphStyle(
            "CertCandidate",
            parent=styles["Heading2"],
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#202124"),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=10,
        )

        cert_target_style = ParagraphStyle(
            "CertTarget",
            parent=styles["Heading2"],
            fontSize=16,
            leading=20,
            textColor=colors.HexColor("#1a73e8"),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            spaceAfter=15,
        )

        cert_meta_style = ParagraphStyle(
            "CertMeta",
            parent=styles["Normal"],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#5f6368"),
            alignment=TA_CENTER,
            fontName="Helvetica",
        )

        story = []
        story.append(Spacer(1, 15))
        story.append(Paragraph("AI CAMPUS PLACEMENT AGENT", cert_subtitle_style))
        story.append(Paragraph("CERTIFICATE OF PLACEMENT READINESS", cert_title_style))
        story.append(Paragraph("OFFICIAL ASSESSMENT &amp; EVALUATION VERIFICATION", cert_subtitle_style))
        story.append(Spacer(1, 15))

        story.append(Paragraph("This official placement readiness certificate is proudly presented for evaluation of:", cert_body_style))

        candidate_name = escape_xml(analysis_data.get("resume_filename", "Candidate Resume"))
        story.append(Paragraph(f"<b>{candidate_name}</b>", cert_candidate_style))

        story.append(Paragraph(
            "Having successfully completed comprehensive multi-agent ATS resume parsing, competitive job matching, "
            "and skill gap benchmarking for the target company:",
            cert_body_style
        ))

        company_name = escape_xml(analysis_data.get("company_name", "General Placement Preparation"))
        story.append(Paragraph(f"<b>{company_name}</b>", cert_target_style))
        story.append(Spacer(1, 10))

        # Metrics Score Table
        ats_score = escape_xml(analysis_data.get("results", {}).get("resume_analysis", {}).get("ats_score", 0))
        match_score = escape_xml(analysis_data.get("results", {}).get("job_match", {}).get("match_percentage", 0))

        score_table_data = [
            [
                Paragraph(f"<b>{ats_score} / 100</b>", cert_candidate_style),
                Paragraph(f"<b>{match_score}%</b>", cert_candidate_style),
            ],
            [
                Paragraph("<b>ATS Resume Score</b>", cert_meta_style),
                Paragraph("<b>Role Match Score</b>", cert_meta_style),
            ],
        ]

        score_table = Table(score_table_data, colWidths=[200, 200])
        score_table.setStyle(
            TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8f9fa")),
                ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#f8f9fa")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#dadce0")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dadce0")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ])
        )
        story.append(score_table)
        story.append(Spacer(1, 30))

        # Verification Footer
        created_at = escape_xml(analysis_data.get("created_at", "N/A"))
        record_id = escape_xml(str(analysis_data.get("analysis_id", ""))[:16])

        footer_table_data = [
            [
                Paragraph(f"<b>Issued On:</b> {created_at}<br/><b>Verification ID:</b> {record_id}", cert_meta_style),
                Paragraph("<b>Status:</b> Verified Placement Candidate<br/><b>Evaluator:</b> AI Campus Placement Agent", cert_meta_style),
            ]
        ]
        footer_table = Table(footer_table_data, colWidths=[250, 250])
        footer_table.setStyle(
            TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEABOVE", (0, 0), (-1, -1), 1, colors.HexColor("#dadce0")),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
            ])
        )
        story.append(footer_table)

        doc.build(story)
        logger.info("Placement certificate PDF compiled successfully.")
        return output_path

    except Exception as exc:
        logger.error("Error generating certificate PDF: %s", str(exc))
        raise RuntimeError(f"Certificate PDF generation failed: {exc}") from exc


def generate_skills_gap_pdf(
    analysis_data: dict,
    output_path: str,
    language: str = DEFAULT_OUTPUT_LOCALE,
) -> str:
    analysis_data = sanitize_report_data(analysis_data)
    """
    Generates a dedicated, beautifully formatted standalone Skills Gap & Upskilling PDF report (#136).
    Includes identified missing skills, priority rankings, learning resources, and mini-project recommendations.
    """
    try:
        _ensure_report_deps()
        locale, used_fallback = resolve_output_locale(language)
        t = lambda key: output_text(key, locale)
        logger.info("Generating standalone Skills Gap PDF report at: %s", output_path)

        gap_company = str(analysis_data.get("company_name") or "Target Company").strip()
        doc = AccessibleDocTemplate(
            output_path,
            title=f"{t('skill_gap')} - {gap_company}",
            author="AI Campus Placement Agent",
            subject="Skills Gap & Upskilling Study Plan",
            lang=locale,
            pagesize=letter,
            rightMargin=45,
            leftMargin=45,
            topMargin=45,
            bottomMargin=45,
        )

        styles = getSampleStyleSheet()

        primary_blue = colors.HexColor("#1a73e8")
        accent_light_blue = colors.HexColor("#e8f0fe")
        dark_text = colors.HexColor("#202124")
        border_grey = colors.HexColor("#dadce0")
        light_grey_bg = colors.HexColor("#f8f9fa")
        high_priority_red = colors.HexColor("#d93025")
        med_priority_orange = colors.HexColor("#f2994a")
        low_priority_green = colors.HexColor("#1e8e3e")

        title_style = ParagraphStyle(
            "SkillsGapTitle",
            parent=styles["Heading1"],
            fontSize=22,
            leading=26,
            textColor=primary_blue,
            alignment=0,
            spaceAfter=4,
        )

        subtitle_style = ParagraphStyle(
            "SkillsGapSubtitle",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#5f6368"),
            spaceAfter=15,
        )

        h2_style = ParagraphStyle(
            "SkillsGapH2",
            parent=styles["Heading2"],
            fontSize=13,
            leading=17,
            textColor=primary_blue,
            spaceBefore=12,
            spaceAfter=8,
            keepWithNext=True,
        )

        body_style = ParagraphStyle(
            "SkillsGapBody",
            parent=styles["Normal"],
            fontSize=9,
            leading=13,
            textColor=dark_text,
        )

        badge_style = ParagraphStyle(
            "SkillsGapBadge",
            parent=styles["Normal"],
            fontSize=8,
            leading=10,
            alignment=TA_CENTER,
            textColor=colors.white,
        )

        story = []

        # Header Title
        story.append(Paragraph(f"<b>{t('skill_gap')}</b>", title_style))
        company = escape_xml(analysis_data.get("company_name", "Target Company"))
        created_at = escape_xml(analysis_data.get("generated_at") or analysis_data.get("created_at") or "Unknown")
        model_label = escape_xml(analysis_data.get("model_name") or "Unknown")
        language_note = t("language_fallback") if used_fallback else t("language_notice")
        story.append(Paragraph(
            f"{t('target_company')}: <b>{company}</b> &bull; Generated: {created_at} &bull; Model: {model_label} &bull; {language_note}",
            subtitle_style,
        ))

        # Skill Gap data extraction
        results = analysis_data.get("results", {}) if isinstance(analysis_data.get("results"), dict) else {}
        skill_gaps = results.get("skill_gap", [])

        if not skill_gaps or not isinstance(skill_gaps, list):
            # Graceful Empty State
            empty_box = [
                [
                    Paragraph(
                        f"<b>{t('no_skill_gaps')}</b><br/><br/>"
                        "Your resume fully satisfies the analyzed baseline requirements for this role. "
                        "Continue sharpening your interview problem solving and algorithmic fundamentals.",
                        body_style
                    )
                ]
            ]
            empty_table = Table(empty_box, colWidths=[520])
            empty_table.setStyle(
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#e6f4ea")),
                    ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#34a853")),
                    ("TOPPADDING", (0, 0), (-1, -1), 16),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
                    ("LEFTPADDING", (0, 0), (-1, -1), 16),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ])
            )
            story.append(empty_table)
        else:
            story.append(Paragraph(f"<b>{t('skill_gap')} ({len(skill_gaps)})</b>", h2_style))

            # Table Header
            table_data = [
                [
                    Paragraph(f"<b>{t('skill')}</b>", body_style),
                    Paragraph(f"<b>{t('importance')}</b>", body_style),
                    Paragraph(f"<b>{t('estimated_time')}</b>", body_style),
                    Paragraph(f"<b>{t('priority')}</b>", body_style),
                    Paragraph(f"<b>{t('learning_resource')}</b>", body_style),
                ]
            ]

            for item in skill_gaps:
                skill_name = escape_xml(item.get("skill", "Core Technical Skill"))
                importance = escape_xml(item.get("importance", "High"))
                learning_time = escape_xml(item.get("learning_time", "1-2 weeks"))
                priority = str(item.get("priority", "Medium")).strip().capitalize()
                resource = escape_xml(item.get("learning_resource", "Documentation & Courseware"))
                proj = escape_xml(item.get("project_suggestion", ""))

                p_bg = high_priority_red if priority == "High" else (med_priority_orange if priority == "Medium" else low_priority_green)

                resource_block = f"<b>{t('resource')}:</b> {resource}"
                if proj:
                    resource_block += f"<br/><b>{t('project')}:</b> {proj}"

                table_data.append([
                    Paragraph(f"<b>{skill_name}</b>", body_style),
                    Paragraph(importance, body_style),
                    Paragraph(learning_time, body_style),
                    Paragraph(f"<b>{priority}</b>", badge_style),
                    Paragraph(resource_block, body_style),
                ])

            gap_table = Table(table_data, colWidths=[100, 75, 65, 60, 220])
            gap_style = [
                ("BACKGROUND", (0, 0), (-1, 0), accent_light_blue),
                ("TEXTCOLOR", (0, 0), (-1, 0), primary_blue),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("ALIGN", (3, 1), (3, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 1, border_grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]

            for row_idx, item in enumerate(skill_gaps, start=1):
                pri = str(item.get("priority", "Medium")).strip().capitalize()
                bg_col = high_priority_red if pri == "High" else (med_priority_orange if pri == "Medium" else low_priority_green)
                gap_style.append(("BACKGROUND", (3, row_idx), (3, row_idx), bg_col))

            gap_table.setStyle(TableStyle(gap_style))
            story.append(gap_table)

        # Footer Notice
        story.append(Spacer(1, 20))
        footer_p = Paragraph(
            f"<i>{t('generated_by')}. Designed to accelerate syllabus roadmap planning and recruiter interview readiness.</i>",
            subtitle_style
        )
        story.append(footer_p)

        doc.build(story)
        logger.info("Skills gap PDF report compiled successfully.")
        return output_path

    except Exception as exc:
        logger.error("Error generating skills gap PDF: %s", str(exc))
        raise RuntimeError(f"Skills gap PDF generation failed: {exc}") from exc


def generate_interview_transcript_pdf(
    session_data: dict,
    output_path: str,
    company_name: str = "Placement",
    summary_data: dict = None,
) -> str:
    """
    Generates a structured, professional PDF transcript of a mock interview session (#161).
    Exports each question, candidate response, dynamic score evaluations (technical accuracy,
    communication clarity, confidence, verbal articulation), AI feedback, STAR framework coaching,
    and aggregate session summary with safe XML escaping.
    """
    try:
        _ensure_report_deps()
        logger.info("Generating Mock Interview Transcript PDF at: %s", output_path)
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        doc = AccessibleDocTemplate(
            output_path,
            title=f"Mock Interview Transcript - {company_name}",
            author="AI Campus Placement Agent",
            subject="Mock Interview Performance & Evaluation Transcript",
            lang="en-US",
            pagesize=letter,
            rightMargin=45,
            leftMargin=45,
            topMargin=45,
            bottomMargin=45,
        )

        styles = getSampleStyleSheet()

        primary_blue = colors.HexColor("#1a73e8")
        accent_light_blue = colors.HexColor("#e8f0fe")
        dark_text = colors.HexColor("#202124")
        border_grey = colors.HexColor("#dadce0")
        light_grey_bg = colors.HexColor("#f8f9fa")

        title_style = ParagraphStyle(
            "TranscriptTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=primary_blue,
            alignment=TA_CENTER,
            spaceAfter=4,
        )

        subtitle_style = ParagraphStyle(
            "TranscriptSubtitle",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#5f6368"),
            alignment=TA_CENTER,
            spaceAfter=14,
        )

        h1_style = ParagraphStyle(
            "TranscriptH1",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=18,
            textColor=primary_blue,
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True,
        )

        h2_style = ParagraphStyle(
            "TranscriptH2",
            parent=styles["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            textColor=dark_text,
            spaceBefore=6,
            spaceAfter=3,
            keepWithNext=True,
        )

        body_style = ParagraphStyle(
            "TranscriptBody",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=dark_text,
        )

        quote_style = ParagraphStyle(
            "TranscriptQuote",
            parent=styles["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#374151"),
        )

        bullet_style = ParagraphStyle(
            "TranscriptBullet",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=dark_text,
            leftIndent=12,
            firstLineIndent=-8,
        )

        table_hdr_style = ParagraphStyle(
            "TranscriptTableHdr",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11.5,
            textColor=colors.white,
            alignment=TA_CENTER,
        )

        table_body_center = ParagraphStyle(
            "TranscriptTableCellCenter",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=dark_text,
            alignment=TA_CENTER,
        )

        table_body_left = ParagraphStyle(
            "TranscriptTableCellLeft",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=dark_text,
        )

        badge_hdr_style = ParagraphStyle(
            "TranscriptBadgeHdr",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=primary_blue,
        )

        story = []

        if not isinstance(session_data, dict):
            session_data = {}

        target_company = escape_xml(company_name or session_data.get("company_name", "Target Company"))
        answers = session_data.get("answers", [])
        if not isinstance(answers, list):
            answers = []

        interviewer_style = escape_xml(
            session_data.get("interviewer_style_name")
            or (session_data.get("questions") and isinstance(session_data["questions"], list) and len(session_data["questions"]) > 0 and session_data["questions"][0].get("interviewer_style_name"))
            or "Friendly HR"
        )

        if summary_data is None:
            try:
                from agents.interview_agent import InterviewAgent
                summary_data = InterviewAgent().calculate_session_summary(answers)
            except Exception:
                summary_data = {
                    "total_answered": len(answers),
                    "overall_score": 0,
                    "category_scores": {},
                    "readiness_verdict": "Completed Session",
                    "summary_feedback": "Mock interview session record.",
                }

        overall_score = summary_data.get("overall_score", 0)
        verdict = escape_xml(summary_data.get("readiness_verdict", "Completed Session"))
        summary_feedback = escape_xml(summary_data.get("summary_feedback", ""))

        # 1. Header Banner
        story.append(Paragraph("<b>AI Mock Interview Session Transcript</b>", title_style))
        story.append(Paragraph(
            f"Candidate Practice Session for <b>{target_company}</b> &bull; Persona: <b>{interviewer_style}</b> &bull; Overall Score: <b>{overall_score}/100</b> ({verdict})",
            subtitle_style
        ))

        # 2. Executive Performance Scorecard
        score_box_data = [
            [
                Paragraph("<b>Overall Score</b>", table_hdr_style),
                Paragraph("<b>Readiness Verdict</b>", table_hdr_style),
                Paragraph("<b>Questions Answered</b>", table_hdr_style),
            ],
            [
                Paragraph(f"<b><font size=14 color='#1a73e8'>{overall_score}/100</font></b>", table_body_center),
                Paragraph(f"<b>{verdict}</b>", table_body_center),
                Paragraph(f"<b>{len(answers)}</b>", table_body_center),
            ],
        ]
        score_table = Table(score_box_data, colWidths=[150, 222, 150])
        score_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), primary_blue),
            ("BACKGROUND", (0, 1), (-1, 1), accent_light_blue),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 1, border_grey),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(score_table)
        story.append(Spacer(1, 10))

        if summary_feedback:
            summary_box = [
                [
                    Paragraph(
                        f"<b>Performance Overview:</b><br/>{summary_feedback}",
                        body_style
                    )
                ]
            ]
            summary_table = Table(summary_box, colWidths=[522])
            summary_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), light_grey_bg),
                ("BOX", (0, 0), (-1, -1), 0.5, border_grey),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]))
            story.append(summary_table)
            story.append(Spacer(1, 10))

        cat_scores = summary_data.get("category_scores", {})
        if cat_scores:
            cat_table_data = [
                [
                    Paragraph("<b>Round / Competency</b>", table_hdr_style),
                    Paragraph("<b>Answered</b>", table_hdr_style),
                    Paragraph("<b>Technical</b>", table_hdr_style),
                    Paragraph("<b>Communication</b>", table_hdr_style),
                    Paragraph("<b>Confidence</b>", table_hdr_style),
                    Paragraph("<b>Avg Score</b>", table_hdr_style),
                ]
            ]
            for cat_name, c_data in cat_scores.items():
                cnt = c_data.get("count", 0)
                tech = c_data.get("technical_accuracy", 0)
                comm = c_data.get("communication_score", 0)
                conf = c_data.get("confidence_score", 0)
                avg = c_data.get("average_score", 0)
                cat_table_data.append([
                    Paragraph(f"<b>{escape_xml(cat_name)}</b>", table_body_left),
                    Paragraph(str(cnt), table_body_center),
                    Paragraph(f"{tech}%", table_body_center),
                    Paragraph(f"{comm}%", table_body_center),
                    Paragraph(f"{conf}%", table_body_center),
                    Paragraph(f"<b>{avg}%</b>", table_body_center),
                ])
            cat_table = Table(cat_table_data, colWidths=[132, 65, 80, 85, 80, 80])
            cat_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), primary_blue),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOX", (0, 0), (-1, -1), 1, border_grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(cat_table)
            story.append(Spacer(1, 12))

        verbal_m = summary_data.get("verbal_metrics")
        if isinstance(verbal_m, dict) and verbal_m:
            avg_verbal = verbal_m.get("average_verbal_clarity", "N/A")
            total_fillers = verbal_m.get("total_filler_words", 0)
            star_rate = verbal_m.get("star_adherence_rate", "N/A")
            v_data = [
                [
                    Paragraph(f"<b>Verbal Articulation:</b> {avg_verbal}%", table_body_center),
                    Paragraph(f"<b>Total Filler Words:</b> {total_fillers}", table_body_center),
                    Paragraph(f"<b>STAR Method Adherence:</b> {star_rate}", table_body_center),
                ]
            ]
            v_table = Table(v_data, colWidths=[174, 174, 174])
            v_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), light_grey_bg),
                ("BOX", (0, 0), (-1, -1), 0.5, border_grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))
            story.append(v_table)
            story.append(Spacer(1, 14))

        # 3. Detailed Questions & Answers Transcript
        story.append(Paragraph("<b>Detailed Q&A Transcript & AI Evaluation</b>", h1_style))
        story.append(Spacer(1, 4))

        if not answers:
            empty_box = [
                [
                    Paragraph(
                        "<b>No interview responses recorded.</b><br/>"
                        "Start your mock interview session to evaluate answers across technical, HR, and behavioral rounds.",
                        body_style,
                    )
                ]
            ]
            empty_table = Table(empty_box, colWidths=[522])
            empty_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), light_grey_bg),
                ("BOX", (0, 0), (-1, -1), 1, border_grey),
                ("PADDING", (0, 0), (-1, -1), 14),
            ]))
            story.append(empty_table)
        else:
            for idx, item in enumerate(answers, 1):
                q_num = item.get("question_index", idx - 1) + 1
                q_type = escape_xml(item.get("type", "General"))
                q_text = escape_xml(item.get("question", "N/A"))
                user_answer = escape_xml(item.get("answer", "No response recorded.")).replace("\n", "<br/>")

                attempts = item.get("attempts", [])
                has_retries = isinstance(attempts, list) and len(attempts) > 1
                attempt_count = len(attempts) if has_retries else 1

                eval_data = item.get("evaluation", {}) if isinstance(item.get("evaluation"), dict) else {}
                tech_score = eval_data.get("technical_accuracy", 50)
                comm_score = eval_data.get("communication_score", 50)
                conf_score = eval_data.get("confidence_score", 50)
                verbal_score = eval_data.get("verbal_clarity_score", comm_score)
                feedback = escape_xml(eval_data.get("feedback", "Evaluation recorded.")).replace("\n", "<br/>")
                suggestions = eval_data.get("suggestions", [])
                if not isinstance(suggestions, list):
                    suggestions = []

                scores_data = [
                    [
                        Paragraph(f"<b>Technical:</b> {tech_score}/100", table_body_center),
                        Paragraph(f"<b>Communication:</b> {comm_score}/100", table_body_center),
                        Paragraph(f"<b>Confidence:</b> {conf_score}/100", table_body_center),
                        Paragraph(f"<b>Verbal Clarity:</b> {verbal_score}/100", table_body_center),
                    ]
                ]
                scores_table = Table(scores_data, colWidths=[130, 130, 130, 132])
                scores_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), accent_light_blue),
                    ("BOX", (0, 0), (-1, -1), 0.5, border_grey),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]))

                hdr_title = f"<b>Question {q_num} &bull; {q_type} Round</b>"
                if has_retries:
                    hdr_title = f"<b>Question {q_num} &bull; {q_type} Round (Attempt {attempt_count} of {attempt_count} - Final Attempt)</b>"

                q_hdr_table = Table(
                    [[Paragraph(hdr_title, badge_hdr_style)]],
                    colWidths=[522]
                )
                q_hdr_table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), light_grey_bg),
                    ("BOX", (0, 0), (-1, -1), 0.5, border_grey),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ]))

                cand_resp_label = "<b>Candidate Response (Final Attempt):</b>" if has_retries else "<b>Candidate Response:</b>"
                q_elements = [
                    q_hdr_table,
                    Spacer(1, 4),
                    Paragraph(f"<b>Question:</b> {q_text}", body_style),
                    Spacer(1, 4),
                    Paragraph(f"{cand_resp_label}<br/>{user_answer}", quote_style),
                    Spacer(1, 6),
                    scores_table,
                    Spacer(1, 6),
                    Paragraph(f"<b>AI Feedback:</b> {feedback}", body_style),
                ]

                # Attempt comparison & addressed feedback in PDF (#467)
                comparison = item.get("comparison")
                if isinstance(comparison, dict) and comparison.get("criteria"):
                    q_elements.append(Spacer(1, 4))
                    q_elements.append(Paragraph("<b>Attempt Comparison & Score Changes:</b>", h2_style))
                    crit = comparison["criteria"]
                    for c_key, c_info in crit.items():
                        c_diff = c_info.get("diff", 0)
                        diff_sign = f"+{c_diff}" if c_diff > 0 else str(c_diff)
                        c_stat = c_info.get("status", "unchanged").capitalize()
                        q_elements.append(Paragraph(
                            f"&bull; <b>{escape_xml(c_info.get('label', c_key))}:</b> {c_info.get('prev_score')}% &rarr; {c_info.get('current_score')}% ({diff_sign} pts) [{c_stat}]",
                            bullet_style
                        ))
                    addressed = comparison.get("addressed_points", [])
                    if addressed:
                        q_elements.append(Paragraph("<b>Addressed Feedback Points:</b>", h2_style))
                        for pt in addressed:
                            q_elements.append(Paragraph(f"&bull; {escape_xml(pt)}", bullet_style))

                # Earlier attempts listing (#467)
                if has_retries:
                    q_elements.append(Spacer(1, 4))
                    q_elements.append(Paragraph("<b>Earlier Attempt History:</b>", h2_style))
                    for prev_att in attempts[:-1]:
                        p_num = prev_att.get("attempt_number", 1)
                        p_ans = escape_xml(prev_att.get("answer", "No response recorded.")).replace("\n", "<br/>")
                        p_eval = prev_att.get("evaluation", {})
                        p_t = p_eval.get("technical_accuracy", 50)
                        p_c = p_eval.get("communication_score", 50)
                        p_cf = p_eval.get("confidence_score", 50)
                        p_v = p_eval.get("verbal_clarity_score", p_c)
                        q_elements.append(Paragraph(
                            f"<b>Attempt {p_num}:</b> {p_ans}<br/>"
                            f"<font color='#5f6368'>Scores: Tech: {p_t}/100 &bull; Comm: {p_c}/100 &bull; Conf: {p_cf}/100 &bull; Verbal: {p_v}/100</font>",
                            quote_style
                        ))

                if suggestions:
                    q_elements.append(Spacer(1, 4))
                    q_elements.append(Paragraph("<b>Improvement Suggestions:</b>", h2_style))
                    for sug in suggestions:
                        q_elements.append(Paragraph(f"&bull; {escape_xml(sug)}", bullet_style))

                star_analysis = eval_data.get("star_analysis")
                if isinstance(star_analysis, dict) and any(
                    k in star_analysis for k in ("situation", "task", "action", "result")
                ):
                    s_stat = escape_xml(str(star_analysis.get("situation", "missing")).capitalize())
                    t_stat = escape_xml(str(star_analysis.get("task", "missing")).capitalize())
                    a_stat = escape_xml(str(star_analysis.get("action", "missing")).capitalize())
                    r_stat = escape_xml(str(star_analysis.get("result", "missing")).capitalize())
                    q_elements.append(Spacer(1, 4))
                    star_line = (
                        f"<b>STAR Structure Checklist:</b> "
                        f"Situation: <b>{s_stat}</b> &bull; "
                        f"Task: <b>{t_stat}</b> &bull; "
                        f"Action: <b>{a_stat}</b> &bull; "
                        f"Result: <b>{r_stat}</b>"
                    )
                    q_elements.append(Paragraph(star_line, body_style))
                    if star_analysis.get("tip"):
                        q_elements.append(Paragraph(
                            f"<b>STAR Tip:</b> {escape_xml(star_analysis.get('tip'))}",
                            body_style
                        ))
                else:
                    star_data = eval_data.get("star_method_analysis") or eval_data.get("star_evaluation")
                    if isinstance(star_data, dict) and star_data.get("feedback"):
                        q_elements.append(Spacer(1, 4))
                        q_elements.append(Paragraph(
                            f"<b>STAR Framework Coaching:</b> {escape_xml(star_data.get('feedback'))}",
                            body_style
                        ))

                fillers = eval_data.get("filler_words_detected", [])
                if fillers and isinstance(fillers, list):
                    q_elements.append(Spacer(1, 3))
                    q_elements.append(Paragraph(
                        f"<b>Filler Words Detected:</b> {escape_xml(', '.join(str(f) for f in fillers))}",
                        body_style
                    ))

                q_elements.append(Spacer(1, 14))

                raw_ans_len = len(item.get("answer", ""))
                if raw_ans_len < 1500:
                    story.append(KeepTogether(q_elements))
                else:
                    story.extend(q_elements)

        # Footer Notice
        story.append(Spacer(1, 15))
        footer_p = Paragraph(
            "<i>Mock Interview Transcript compiled by AI Campus Placement Agent. Designed for student performance review and placement preparation.</i>",
            subtitle_style
        )
        story.append(footer_p)

        doc.build(story)
        logger.info("Mock Interview Transcript PDF compiled successfully.")
        return output_path

    except Exception as exc:
        logger.error("Error generating mock interview transcript PDF: %s", str(exc))
        raise RuntimeError(f"Mock interview transcript PDF generation failed: {exc}") from exc


def generate_interview_transcript_markdown(
    session_data: dict,
    company_name: str = "Placement",
    summary_data: dict = None,
) -> str:
    """
    Generates a structured Markdown / plain-text transcript of a mock interview session (#161).
    Includes overall session scorecard, category breakdown, and detailed per-question Q&A pairs
    with scores, feedback, suggestions, and verbal communication indicators.
    """
    if not isinstance(session_data, dict):
        session_data = {}

    target_company = company_name or session_data.get("company_name", "Target Company")
    answers = session_data.get("answers", [])
    if not isinstance(answers, list):
        answers = []

    if summary_data is None:
        try:
            from agents.interview_agent import InterviewAgent
            summary_data = InterviewAgent().calculate_session_summary(answers)
        except Exception:
            summary_data = {
                "total_answered": len(answers),
                "overall_score": 0,
                "category_scores": {},
                "readiness_verdict": "Completed Session",
                "summary_feedback": "Mock interview session record.",
            }

    total_ans = len(answers)
    overall_score = summary_data.get("overall_score", 0)
    verdict = summary_data.get("readiness_verdict", "Completed Session")
    summary_feedback = summary_data.get("summary_feedback", "")

    interviewer_style = (
        session_data.get("interviewer_style_name")
        or (session_data.get("questions") and isinstance(session_data["questions"], list) and len(session_data["questions"]) > 0 and session_data["questions"][0].get("interviewer_style_name"))
        or "Friendly HR"
    )

    lines = [
        f"# AI Mock Interview Session Transcript — {target_company}",
        "",
        f"- **Target Company:** {target_company}",
        f"- **Interviewer Persona:** {interviewer_style}",
        f"- **Total Questions Answered:** {total_ans}",
        f"- **Overall Performance Score:** {overall_score}/100",
        f"- **Readiness Verdict:** {verdict}",
        "",
        "## Executive Performance Summary",
        "",
        summary_feedback if summary_feedback else "Session completed.",
        "",
    ]

    cat_scores = summary_data.get("category_scores", {})
    if cat_scores:
        lines.extend([
            "### Competency Breakdown",
            "",
            "| Round / Category | Questions | Technical Accuracy | Communication | Confidence | Average Score |",
            "| :--- | :---: | :---: | :---: | :---: | :---: |",
        ])
        for cat_name, c_data in cat_scores.items():
            cnt = c_data.get("count", 0)
            tech = c_data.get("technical_accuracy", 0)
            comm = c_data.get("communication_score", 0)
            conf = c_data.get("confidence_score", 0)
            avg = c_data.get("average_score", 0)
            lines.append(f"| {cat_name} | {cnt} | {tech}% | {comm}% | {conf}% | **{avg}%** |")
        lines.append("")

    verbal_m = summary_data.get("verbal_metrics")
    if isinstance(verbal_m, dict) and verbal_m:
        lines.extend([
            "### Verbal & Speech Articulation Telemetry",
            "",
            f"- **Average Verbal Clarity:** {verbal_m.get('average_verbal_clarity', 'N/A')}%",
            f"- **Total Filler Words:** {verbal_m.get('total_filler_words', 0)}",
            f"- **STAR Method Adherence:** {verbal_m.get('star_adherence_rate', 'N/A')}",
            "",
        ])

    timing_m = summary_data.get("timing_summary")
    if isinstance(timing_m, dict) and timing_m:
        lines.extend([
            "### Timed Answer Mode Performance",
            "",
            f"- **Total Timed Questions:** {timing_m.get('total_timed_questions', 0)}",
            f"- **Average Time per Answer:** {timing_m.get('average_time_formatted', 'N/A')}",
            f"- **Answers Within Time Limit:** {timing_m.get('within_limit_count', 0)} ({timing_m.get('within_limit_percentage', 0)}%)",
            "",
        ])

    lines.extend([
        "---",
        "",
        "## Detailed Questions & Answers Transcript",
        "",
    ])

    if not answers:
        lines.extend([
            "*No interview responses recorded for this session.*",
            "",
        ])
    else:
        for idx, item in enumerate(answers, 1):
            q_num = item.get("question_index", idx - 1) + 1
            q_type = item.get("type", "General")
            q_text = item.get("question", "N/A")
            ans_text = item.get("answer", "No response recorded.")
            eval_data = item.get("evaluation", {}) if isinstance(item.get("evaluation"), dict) else {}

            attempts = item.get("attempts", [])
            has_retries = isinstance(attempts, list) and len(attempts) > 1
            attempt_count = len(attempts) if has_retries else 1

            tech = eval_data.get("technical_accuracy", 50)
            comm = eval_data.get("communication_score", 50)
            conf = eval_data.get("confidence_score", 50)
            verbal = eval_data.get("verbal_clarity_score", comm)

            evaluated_scores = [
                f"- Technical Accuracy: **{tech}/100**",
                f"- Communication Score: **{comm}/100**",
                f"- Confidence Score: **{conf}/100**",
                f"- Verbal Clarity: **{verbal}/100**",
            ]
            t_disp = item.get("time_display") or eval_data.get("time_display")
            if t_disp:
                evaluated_scores.append(f"- Timing: **{t_disp.capitalize()}**")

            q_title_suffix = f" (Attempt {attempt_count} of {attempt_count} - Final Attempt)" if has_retries else ""
            lines.extend([
                f"### Question {q_num} [{q_type} Round]{q_title_suffix}",
                f"**Question:** {q_text}",
                "",
                f"**Candidate Response{' (Final Attempt)' if has_retries else ''}:**",
                f"> {ans_text}",
                "",
                f"**Evaluated Scores{' (Final Attempt)' if has_retries else ''}:**",
                *evaluated_scores,
                "",
            ])

            feedback = eval_data.get("feedback")
            if feedback:
                lines.extend([
                    f"**AI Feedback:** {feedback}",
                    "",
                ])

            # Attempt comparison & addressed feedback in Markdown (#467)
            comparison = item.get("comparison")
            if isinstance(comparison, dict) and comparison.get("criteria"):
                crit = comparison["criteria"]
                lines.extend([
                    "**Attempt Comparison (Score Differences):**",
                ])
                for c_key, c_info in crit.items():
                    c_diff = c_info.get("diff", 0)
                    diff_sign = f"+{c_diff}" if c_diff > 0 else str(c_diff)
                    c_stat = c_info.get("status", "unchanged").capitalize()
                    c_label = c_info.get("label", c_key)
                    lines.append(f"- **{c_label}:** {c_info.get('prev_score')}% \u2192 {c_info.get('current_score')}% ({diff_sign} pts) [{c_stat}]")

                if comparison.get("overall"):
                    ov = comparison["overall"]
                    ov_diff = ov.get("diff", 0)
                    ov_sign = f"+{ov_diff}" if ov_diff > 0 else str(ov_diff)
                    lines.append(f"- **Overall Performance Change:** {ov.get('prev_score')}% \u2192 {ov.get('current_score')}% ({ov_sign} pts) [{ov.get('status', 'unchanged').capitalize()}]")
                lines.append("")

                addressed = comparison.get("addressed_points", [])
                if addressed:
                    lines.append("**Addressed Feedback Points:**")
                    for pt in addressed:
                        lines.append(f"- {pt}")
                    lines.append("")

            # Earlier attempts history listing (#467)
            if has_retries:
                lines.extend([
                    "**Earlier Attempt History:**",
                    "",
                ])
                for prev_att in attempts[:-1]:
                    p_num = prev_att.get("attempt_number", 1)
                    p_ans = prev_att.get("answer", "No response recorded.")
                    p_eval = prev_att.get("evaluation", {})
                    p_t = p_eval.get("technical_accuracy", 50)
                    p_c = p_eval.get("communication_score", 50)
                    p_cf = p_eval.get("confidence_score", 50)
                    p_v = p_eval.get("verbal_clarity_score", p_c)
                    p_fb = p_eval.get("feedback", "")
                    lines.extend([
                        f"- **Attempt {p_num}:**",
                        f"  - Response: > {p_ans}",
                        f"  - Scores: Technical: {p_t}/100 | Communication: {p_c}/100 | Confidence: {p_cf}/100 | Verbal: {p_v}/100",
                    ])
                    if p_fb:
                        lines.append(f"  - Feedback: {p_fb}")
                    lines.append("")

            suggestions = eval_data.get("suggestions", [])
            if suggestions and isinstance(suggestions, list):
                lines.append("**Improvement Suggestions:**")
                for s in suggestions:
                    lines.append(f"- {s}")
                lines.append("")

            star_analysis = eval_data.get("star_analysis")
            if (
                isinstance(star_analysis, dict)
                and any(k in star_analysis for k in ("situation", "task", "action", "result"))
            ):
                s_stat = str(star_analysis.get("situation", "missing")).capitalize()
                t_stat = str(star_analysis.get("task", "missing")).capitalize()
                a_stat = str(star_analysis.get("action", "missing")).capitalize()
                r_stat = str(star_analysis.get("result", "missing")).capitalize()
                lines.extend([
                    f"- **STAR Structure Checklist:** Situation: **{s_stat}** | Task: **{t_stat}** | Action: **{a_stat}** | Result: **{r_stat}**",
                ])
                if star_analysis.get("tip"):
                    lines.append(f"- **STAR Tip:** {star_analysis.get('tip')}")
                lines.append("")
            else:
                star_data = eval_data.get("star_method_analysis") or eval_data.get("star_evaluation")
                if isinstance(star_data, dict) and star_data.get("feedback"):
                    lines.extend([
                        f"**STAR Framework Coaching:** {star_data.get('feedback')}",
                        "",
                    ])

            fillers = eval_data.get("filler_words_detected", [])
            if fillers and isinstance(fillers, list):
                lines.extend([
                    f"**Filler Words Detected ({len(fillers)}):** {', '.join(str(f) for f in fillers)}",
                    "",
                ])

            lines.extend([
                "---",
                "",
            ])

    return "\n".join(lines)





def generate_student_preparation_summary_pdf(
    summary_data: dict,
    output_path: str,
    language: str = DEFAULT_OUTPUT_LOCALE,
) -> str:
    """
    Generates a comprehensive printable PDF placement preparation summary report (#200).
    Aggregates profile readiness, resume analysis findings, coding performance,
    mock interview analytics, completed preparation tasks, and identified skill gaps.
    """
    try:
        _ensure_report_deps()
        locale, used_fallback = resolve_output_locale(language)
        t = lambda key: output_text(key, locale)
        logger.info("Generating Student Preparation Summary PDF at: %s", output_path)

        doc = AccessibleDocTemplate(
            output_path,
            title="Student Placement Preparation Summary",
            author="AI Campus Placement Agent",
            subject="Placement Preparation & Readiness Summary",
            lang=locale,
            pagesize=letter,
            rightMargin=54,
            leftMargin=54,
            topMargin=54,
            bottomMargin=54,
        )

        styles = getSampleStyleSheet()
        primary_blue = colors.HexColor("#1a73e8")
        dark_text_color = colors.HexColor("#202124")
        light_grey_bg = colors.HexColor("#f8f9fa")
        border_grey = colors.HexColor("#dadce0")

        title_style = ParagraphStyle(
            "PrepSummaryTitle",
            parent=styles["Heading1"],
            fontSize=22,
            leading=26,
            textColor=primary_blue,
            alignment=TA_CENTER,
            spaceAfter=6,
        )
        subtitle_style = ParagraphStyle(
            "PrepSummarySubtitle",
            parent=styles["Normal"],
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#5f6368"),
            alignment=TA_CENTER,
            spaceAfter=15,
        )
        section_heading = ParagraphStyle(
            "PrepSummarySection",
            parent=styles["Heading2"],
            fontSize=13,
            leading=17,
            textColor=primary_blue,
            spaceBefore=12,
            spaceAfter=6,
        )
        body_style = ParagraphStyle(
            "PrepSummaryBody",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            textColor=dark_text_color,
        )
        body_bold = ParagraphStyle(
            "PrepSummaryBodyBold",
            parent=body_style,
            fontName="Helvetica-Bold",
        )

        elements = []

        # 1. Title & Header
        elements.append(Paragraph(t("prep_summary_title"), title_style))
        student_id = escape_xml(summary_data.get("student_id", "Candidate"))
        language_note = t("language_fallback") if used_fallback else t("language_notice")
        elements.append(Paragraph(
            f"{t('candidate')}: <b>{student_id}</b> &bull; {t('generated_by')} &bull; {language_note}",
            subtitle_style,
        ))
        elements.append(Spacer(1, 10))

        # 2. Profile & Placement Readiness Box
        profile = summary_data.get("profile", {})
        completion = summary_data.get("completion", {})
        comp_pct = completion.get("completion_percentage", 0)

        name_str = escape_xml(profile.get("full_name") or student_id)
        dept_str = escape_xml(profile.get("department") or "Not Specified")
        grad_str = escape_xml(profile.get("grad_year") or "2026")
        cgpa_str = escape_xml(profile.get("cgpa") or "N/A")
        role_str = escape_xml(profile.get("target_role") or "Software Development Engineer")
        comp_str = escape_xml(profile.get("target_company") or "General Tech")

        profile_table_data = [
            [
                Paragraph(f"<b>{t('candidate_name')}:</b>", body_style),
                Paragraph(name_str, body_style),
                Paragraph(f"<b>{t('profile_readiness')}:</b>", body_style),
                Paragraph(f"<b>{comp_pct}%</b>", body_bold),
            ],
            [
                Paragraph(f"<b>{t('department')}:</b>", body_style),
                Paragraph(dept_str, body_style),
                Paragraph(f"<b>{t('graduation_year')}:</b>", body_style),
                Paragraph(str(grad_str), body_style),
            ],
            [
                Paragraph(f"<b>{t('target_role')}:</b>", body_style),
                Paragraph(role_str, body_style),
                Paragraph(f"<b>{t('target_company')}:</b>", body_style),
                Paragraph(comp_str, body_style),
            ]
        ]
        prof_t = Table(profile_table_data, colWidths=[110, 150, 110, 130])
        prof_t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), light_grey_bg),
            ("BOX", (0, 0), (-1, -1), 1, border_grey),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(prof_t)
        elements.append(Spacer(1, 12))

        # 3. Resume Analysis Findings
        elements.append(Paragraph(f"1. {t('resume_details')}", section_heading))
        latest_analysis = summary_data.get("latest_analysis")
        if latest_analysis and latest_analysis.get("results"):
            res = latest_analysis["results"]
            ats = res.get("ats_score") or (res.get("resume_analysis", {}).get("ats_score") if isinstance(res.get("resume_analysis"), dict) else 75)
            match_pct = res.get("job_match_score") or (res.get("job_match", {}).get("match_percentage") if isinstance(res.get("job_match"), dict) else 70)
            resume_file = escape_xml(latest_analysis.get("resume_filename", "Uploaded Resume"))

            analysis_summary = [
                [Paragraph(f"<b>{t('evaluated_resume')}:</b>", body_style), Paragraph(resume_file, body_style)],
                [Paragraph(f"<b>{t('ats_optimization')}:</b>", body_style), Paragraph(f"<b>{ats}/100</b>", body_bold)],
                [Paragraph(f"<b>{t('job_match_likelihood')}:</b>", body_style), Paragraph(f"<b>{match_pct}%</b>", body_bold)],
            ]
            at = Table(analysis_summary, colWidths=[160, 340])
            at.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f1f3f4")),
                ("BOX", (0, 0), (-1, -1), 0.5, border_grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            elements.append(at)
        else:
            elements.append(Paragraph(f"<i>{t('no_analysis')}</i>", body_style))
        elements.append(Spacer(1, 10))

        # 4. Coding Practice Progress
        elements.append(Paragraph(f"2. {t('coding_assessment')}", section_heading))
        c_stats = summary_data.get("coding_stats", {})
        c_total = c_stats.get("total_submissions", 0)
        c_passed = c_stats.get("passed_count", 0)
        c_rate = round((c_passed / c_total) * 100) if c_total > 0 else 0

        coding_table_data = [
            [
                Paragraph(f"<b>{t('total_attempted')}</b>", body_style),
                Paragraph(f"<b>{t('passed_accepted')}</b>", body_style),
                Paragraph(f"<b>{t('success_rate')}</b>", body_style),
            ],
            [
                Paragraph(str(c_total), body_bold),
                Paragraph(str(c_passed), body_bold),
                Paragraph(f"{c_rate}%", body_bold),
            ]
        ]
        ct = Table(coding_table_data, colWidths=[165, 165, 170])
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f0fe")),
            ("BACKGROUND", (0, 1), (-1, 1), colors.white),
            ("BOX", (0, 0), (-1, -1), 1, border_grey),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(ct)
        elements.append(Spacer(1, 10))

        # 5. Mock Interview Performance
        elements.append(Paragraph(f"3. {t('mock_interview')}", section_heading))
        i_stats = summary_data.get("interview_stats", {})
        i_sessions = i_stats.get("total_sessions", 0)
        i_questions = i_stats.get("total_questions_answered", 0)
        i_avg = i_stats.get("average_score", 0.0)

        interview_table_data = [
            [
                Paragraph("<b>Mock Rounds Conducted</b>", body_style),
                Paragraph("<b>Questions Answered</b>", body_style),
                Paragraph("<b>Average Performance Rating</b>", body_style),
            ],
            [
                Paragraph(str(i_sessions), body_bold),
                Paragraph(str(i_questions), body_bold),
                Paragraph(f"{i_avg}/100", body_bold),
            ]
        ]
        it = Table(interview_table_data, colWidths=[165, 165, 170])
        it.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f0fe")),
            ("BACKGROUND", (0, 1), (-1, 1), colors.white),
            ("BOX", (0, 0), (-1, -1), 1, border_grey),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(it)
        elements.append(Spacer(1, 10))

        # 6. Completed Preparation Tasks & Skill Gaps
        elements.append(Paragraph("4. Preparation Milestones & Identified Skill Gaps", section_heading))
        skill_gaps = summary_data.get("skill_gaps", [])
        if skill_gaps and isinstance(skill_gaps, list):
            gap_table_data = [[
                Paragraph("<b>Identified Skill Gap</b>", body_style),
                Paragraph("<b>Priority</b>", body_style),
                Paragraph("<b>Estimated Learning Time</b>", body_style)
            ]]
            for g in skill_gaps[:5]:
                s_name = escape_xml(g.get("skill") if isinstance(g, dict) else str(g))
                prio = escape_xml(g.get("priority", "High") if isinstance(g, dict) else "High")
                t_est = escape_xml(g.get("learning_time", "2 weeks") if isinstance(g, dict) else "2 weeks")
                gap_table_data.append([
                    Paragraph(s_name, body_style),
                    Paragraph(prio, body_style),
                    Paragraph(t_est, body_style)
                ])
            gt = Table(gap_table_data, colWidths=[240, 120, 140])
            gt.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), light_grey_bg),
                ("BOX", (0, 0), (-1, -1), 0.5, border_grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            elements.append(gt)
        else:
            elements.append(Paragraph("<i>No critical skill gaps flagged. Continue refreshing core CS algorithms and system designs.</i>", body_style))

        elements.append(Spacer(1, 15))
        tasks_count = summary_data.get("completed_tasks_count", 0)
        apps_summary = summary_data.get("applications_summary", {})
        apps_count = apps_summary.get("total", 0)

        footer_text = f"<b>Milestones Completed:</b> {tasks_count} checklist action items &bull; <b>Active Job Applications:</b> {apps_count}"
        elements.append(Paragraph(footer_text, subtitle_style))

        doc.build(elements)
        logger.info("Student Preparation Summary PDF generated successfully.")
        return output_path

    except Exception as e:
        logger.error("Error generating Student Preparation Summary PDF: %s", str(e))
        raise e


# ==============================================================================
# COMPANY INTERVIEW CHEAT SHEET GENERATION (#433)
# ==============================================================================

def generate_company_cheat_sheet_pdf(
    company_name: str,
    company_data: dict,
    output_path: str,
    skill_gaps: list = None,
) -> str:
    """
    Generates a concise, single-page printable interview revision cheat sheet PDF (#433).
    Includes:
      - Company overview
      - Typical hiring process & interview rounds
      - Key topics to revise
      - Top required skills
      - Student's top 3 identified skill gaps for that company (skipped gracefully if none)
      - Quick drive-day revision tips

    Guarantees strict single-page layout by truncating long dynamic strings with '...'
    and safely escaping XML/HTML special characters (&, <, >, quotes, C++).
    """
    try:
        _ensure_report_deps()
        logger.info("Generating one-page Company Cheat Sheet PDF for '%s' at: %s", company_name, output_path)

        def _truncate(text: Any, max_chars: int) -> str:
            if not text:
                return ""
            clean_str = str(text).strip()
            if len(clean_str) <= max_chars:
                return clean_str
            return clean_str[: max_chars - 3].rstrip() + "..."

        doc = AccessibleDocTemplate(
            output_path,
            title=f"{company_name} Interview Revision Cheat Sheet",
            author="AI Campus Placement Agent",
            subject="Company Interview Revision Cheat Sheet",
            lang="en-US",
            pagesize=letter,
            leftMargin=36,
            rightMargin=36,
            topMargin=32,
            bottomMargin=32,
        )

        styles = getSampleStyleSheet()
        primary_blue = colors.HexColor("#1a73e8")
        dark_text = colors.HexColor("#202124")
        muted_text = colors.HexColor("#5f6368")

        title_style = ParagraphStyle(
            "CheatSheetTitle",
            parent=styles["Heading1"],
            fontSize=15,
            leading=18,
            textColor=primary_blue,
            spaceAfter=2,
        )
        sub_style = ParagraphStyle(
            "CheatSheetSub",
            parent=styles["Normal"],
            fontSize=8,
            leading=10,
            textColor=muted_text,
            spaceAfter=4,
        )
        sec_hdr = ParagraphStyle(
            "CheatSheetSecHdr",
            parent=styles["Heading3"],
            fontSize=9.5,
            leading=12,
            textColor=primary_blue,
            spaceBefore=3,
            spaceAfter=2,
            keepWithNext=True,
        )
        body_style = ParagraphStyle(
            "CheatSheetBody",
            parent=styles["Normal"],
            fontSize=7.8,
            leading=10.2,
            textColor=dark_text,
        )
        bullet_style = ParagraphStyle(
            "CheatSheetBullet",
            parent=styles["Normal"],
            fontSize=7.8,
            leading=10.2,
            textColor=dark_text,
            leftIndent=6,
        )

        story = []

        # 1. Header
        esc_comp = escape_xml(company_name or "Target Company")
        story.append(Paragraph(f"<b>{esc_comp} &mdash; Interview Preparation Cheat Sheet</b>", title_style))
        story.append(
            Paragraph(
                "Essential revision guide for campus recruitment drive &bull; Generated by AI Campus Placement Agent",
                sub_style,
            )
        )

        # 2. Company Overview
        overview_txt = _truncate(company_data.get("overview", "Campus hiring company profile."), 260)
        story.append(Paragraph("<b>Company Overview</b>", sec_hdr))
        story.append(Paragraph(escape_xml(overview_txt), body_style))
        story.append(Spacer(1, 3))

        # 3. Typical Hiring Workflow & Interview Rounds
        story.append(Paragraph("<b>Typical Hiring Workflow & Interview Rounds</b>", sec_hdr))
        process_txt = _truncate(company_data.get("hiring_process", "Online Assessment followed by Technical and HR interview rounds."), 200)
        tech_txt = _truncate(company_data.get("technical_rounds", "Core Computer Science, Data Structures & Algorithms, and project discussions."), 200)
        hr_txt = _truncate(company_data.get("hr_rounds", "Behavioral questions, culture fit, communication, and candidate aspirations."), 160)

        story.append(Paragraph(f"<b>&bull; Workflow:</b> {escape_xml(process_txt)}", bullet_style))
        story.append(Paragraph(f"<b>&bull; Technical Rounds:</b> {escape_xml(tech_txt)}", bullet_style))
        story.append(Paragraph(f"<b>&bull; HR / Behavioral:</b> {escape_xml(hr_txt)}", bullet_style))
        story.append(Spacer(1, 3))

        # 4. Key Topics & Top Skills to Revise (Two-column layout)
        raw_topics = company_data.get("frequent_topics", [])
        raw_skills = company_data.get("required_skills", [])
        topics = (raw_topics if isinstance(raw_topics, list) else [])[:5]
        skills = (raw_skills if isinstance(raw_skills, list) else [])[:5]

        topics_col = [Paragraph("<b>Key Interview Topics</b>", sec_hdr)]
        if topics:
            for t_item in topics:
                topics_col.append(Paragraph(f"&bull; {escape_xml(_truncate(t_item, 50))}", bullet_style))
        else:
            topics_col.append(Paragraph("&bull; Core Data Structures & Algorithms", bullet_style))
            topics_col.append(Paragraph("&bull; System Architecture & Clean Code", bullet_style))

        skills_col = [Paragraph("<b>Top Skills to Revise</b>", sec_hdr)]
        if skills:
            for s_item in skills:
                skills_col.append(Paragraph(f"&bull; {escape_xml(_truncate(s_item, 50))}", bullet_style))
        else:
            skills_col.append(Paragraph("&bull; Programming (Java / Python / C++)", bullet_style))
            skills_col.append(Paragraph("&bull; DBMS, SQL & Operating Systems", bullet_style))

        two_col_table = Table([[topics_col, skills_col]], colWidths=[270, 270])
        two_col_table.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ])
        )
        story.append(two_col_table)
        story.append(Spacer(1, 3))

        # 5. Student's Top 3 Identified Skill Gaps (Skipped gracefully if no analysis or empty gaps)
        gaps_list = [g for g in (skill_gaps or []) if g and str(g).strip()]
        if gaps_list:
            story.append(Paragraph("<b>Your Top 3 Identified Skill Gaps to Focus On</b>", sec_hdr))
            for g_item in gaps_list[:3]:
                clean_gap = _truncate(g_item, 65)
                story.append(
                    Paragraph(
                        f'&bull; <font color="#d93025"><b>Action Item:</b></font> Prioritize revising <b>{escape_xml(clean_gap)}</b> before this drive.',
                        bullet_style,
                    )
                )
            story.append(Spacer(1, 3))

        # 6. Quick Revision & Drive Day Tips
        prep_tips = _truncate(
            company_data.get(
                "prep_tips",
                "Practice under timed constraints, articulate problem-solving trade-offs, and revise past resume projects."
            ),
            220,
        )
        if prep_tips:
            story.append(Paragraph("<b>Quick Revision & Drive Day Tips</b>", sec_hdr))
            story.append(Paragraph(f"<i>{escape_xml(prep_tips)}</i>", body_style))

        doc.build(story)
        logger.info("Successfully generated one-page Company Cheat Sheet PDF for '%s'.", company_name)
        return output_path

    except Exception as e:
        logger.error("Error generating Company Cheat Sheet PDF for '%s': %s", company_name, str(e))
        raise e
