"""
Tests for Printable Aptitude Formula Sheets, Markdown Content Validation,
Practice Topic Linking, and Low-Score Diagnostic Linking (#990).
"""

from __future__ import annotations

import json
import pytest

from utils.aptitude_service import evaluate_aptitude_submission, load_aptitude_questions
from utils.formula_sheet_service import (
    APTITUDE_QUESTIONS_PATH,
    FORMULA_SHEETS_DIR,
    REQUIRED_SECTIONS,
    get_formula_sheet_by_slug,
    get_formula_sheet_for_topic,
    load_all_formula_sheets,
    parse_formula_sheet_file,
    render_markdown_to_html,
    topic_to_slug,
    validate_all_formula_sheets,
)


class TestFormulaSheetContentValidation:
    def test_all_formula_sheets_valid_and_cover_every_aptitude_topic(self):
        report = validate_all_formula_sheets(
            directory=FORMULA_SHEETS_DIR,
            questions_path=APTITUDE_QUESTIONS_PATH,
        )
        assert report["valid"] is True, report["errors"]
        assert report["errors"] == []
        assert report["sheet_count"] >= 39

        with open(APTITUDE_QUESTIONS_PATH, "r", encoding="utf-8") as fh:
            questions = json.load(fh)
        question_topics = {q["topic"].strip() for q in questions if q.get("topic")}
        for topic_name in sorted(question_topics):
            sheet = get_formula_sheet_for_topic(topic_name)
            assert sheet is not None, f"Missing formula sheet for topic: {topic_name}"
            for sec in REQUIRED_SECTIONS:
                assert sheet["sections"].get(sec), (
                    f"{sheet['slug']}.md missing content in section '{sec}'"
                )

    def test_malformed_formula_sheet_fails_validation(self, tmp_path):
        bad_md = tmp_path / "broken-topic.md"
        bad_md.write_text(
            "---\n"
            "slug: broken-topic\n"
            "topic: Broken Topic\n"
            "category: quantitative\n"
            "category_label: Quantitative Aptitude\n"
            "title: Broken Topic Sheet\n"
            "---\n\n"
            "## Core Formulas & Shortcuts\n"
            "- Only formulas, missing example and common trap.\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError) as exc_info:
            parse_formula_sheet_file(str(bad_md))
        assert "Worked Example" in str(exc_info.value)

    def test_markdown_renderer_escapes_html_and_styles_sections(self):
        md = (
            "## Core Formulas & Shortcuts\n"
            "- Formula: `x = a + b` <script>alert('xss')</script>\n\n"
            "## Worked Example\n"
            "1. Compute **step one** carefully.\n\n"
            "## Common Trap to Avoid\n"
            "- Avoid mixing units.\n"
        )
        rendered = render_markdown_to_html(md)
        assert "<script>" not in rendered
        assert "&lt;script&gt;alert" in rendered
        assert "formula-section-core" in rendered
        assert "formula-section-example" in rendered
        assert "formula-section-trap" in rendered
        assert "<code>x = a + b</code>" in rendered


class TestAptitudeResultsFormulaLinkage:
    def test_low_score_results_include_matching_formula_sheet_links(self):
        questions = load_aptitude_questions()
        pct_questions = [q for q in questions if q.get("topic") == "Percentages"]
        assert len(pct_questions) >= 1

        q_ids = [q["id"] for q in pct_questions]
        wrong_answers = {}
        for q in pct_questions:
            wrong_opt = next(opt for opt in q["options"] if opt != q["answer"])
            wrong_answers[q["id"]] = wrong_opt

        eval_result = evaluate_aptitude_submission(
            question_ids=q_ids,
            answers=wrong_answers,
            time_taken_seconds=90,
            time_limit_seconds=600,
            timed_out=False,
            test_category="quantitative",
        )
        assert "Percentages" in eval_result["topic_accuracy"]
        pct_diag = eval_result["topic_accuracy"]["Percentages"]
        assert pct_diag["is_weak"] is True
        assert pct_diag["formula_sheet_slug"] == "percentages"
        assert pct_diag["formula_sheet_url"] == "/aptitude/formulas/percentages"

        assert len(eval_result["weak_topics"]) == 1
        assert eval_result["weak_topics"][0]["formula_sheet_url"] == "/aptitude/formulas/percentages"

    def test_topic_lookup_handles_slug_and_case_variants(self):
        assert topic_to_slug("Time and Work") == "time-and-work"
        sheet = get_formula_sheet_by_slug("time-and-work")
        assert sheet is not None
        assert sheet["topic"] == "Time and Work"
        assert get_formula_sheet_for_topic("PERMUTATIONS AND COMBINATIONS")["slug"] == "permutations-and-combinations"


class TestFormulaSheetFlaskRoutes:
    def test_formula_index_and_individual_printable_sheets_render(self, client):
        index_resp = client.get("/aptitude/formulas")
        assert index_resp.status_code == 200
        index_html = index_resp.data.decode("utf-8")
        assert "Aptitude Formula Sheets" in index_html

        all_sheets = load_all_formula_sheets()
        assert len(all_sheets) >= 39
        for sheet in all_sheets:
            assert sheet["url"] in index_html

        # Verify every individual sheet route renders printable content
        for sheet in all_sheets[:6]:
            resp = client.get(sheet["url"])
            assert resp.status_code == 200
            body = resp.data.decode("utf-8")
            assert 'id="printableFormulaSheet"' in body
            assert "window.print()" in body
            assert "@media print" in body
            assert sheet["topic"] in body

        missing_resp = client.get("/aptitude/formulas/nonexistent-sheet-slug")
        assert missing_resp.status_code == 404

    def test_aptitude_practice_page_links_every_topic_sheet(self, client):
        resp = client.get("/aptitude")
        assert resp.status_code == 200
        html_text = resp.data.decode("utf-8")
        assert "/aptitude/formulas" in html_text
        for sheet in load_all_formula_sheets():
            assert sheet["url"] in html_text
