"""
Tests for CGPA, Percentage, and 4.0 GPA Converter (#1148)
=========================================================
Covers:
1. Sample & boundary conversions across 10-point CGPA, percentage, and 4.0 GPA.
2. Configurable university-specific CGPA-to-percentage multiplier (default 9.5).
3. Range/multiplier/type validation with clear error messages.
4. Profile persistence of `(grade_value, grade_scale, cgpa_multiplier)` and canonical `cgpa`.
5. Eligibility engine scale conversion support.
6. `/api/grade-converter/convert`, `/profile`, and `/eligibility-checker` routes.
"""

import sqlite3

import pytest

import config
from db.coding_practice import save_student_profile
from db.migrations import run_migrations
from utils.eligibility_engine import EligibilityValidationError, validate_student_academics
from utils.grade_converter_service import (
    DEFAULT_CGPA_MULTIPLIER,
    GradeConversionError,
    convert_grade,
    format_profile_grade_summary,
)


@pytest.fixture
def isolated_grade_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "grade_test.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_file)
    run_migrations(db_file)
    return db_file


@pytest.fixture
def client(isolated_grade_db):
    from app import app

    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


class TestGradeConverterService:
    """Unit tests covering every scale conversion, boundaries, multipliers, and errors."""

    def test_cgpa_10_to_percentage_and_gpa4_samples_and_boundaries(self):
        # Boundary: 0.0
        zero = convert_grade(0.0, from_scale="cgpa_10")
        assert zero["multiplier"] == DEFAULT_CGPA_MULTIPLIER == 9.5
        assert zero["converted"] == {"cgpa_10": 0.0, "percentage": 0.0, "gpa_4": 0.0}
        assert "9.5" in zero["formula_explanation"]

        # Sample: 8.5 CGPA with default 9.5 multiplier
        sample = convert_grade(8.5, from_scale="cgpa_10")
        assert sample["converted"]["cgpa_10"] == 8.5
        assert sample["converted"]["percentage"] == 80.75
        assert sample["converted"]["gpa_4"] == 3.4
        assert "University-specific" in sample["multiplier_note"]

        # Boundary: 10.0 CGPA with default 9.5 vs custom 10.0 multiplier
        top_default = convert_grade(10.0, from_scale="cgpa_10")
        assert top_default["converted"] == {"cgpa_10": 10.0, "percentage": 95.0, "gpa_4": 4.0}

        top_custom = convert_grade(10.0, from_scale="cgpa_10", multiplier=10.0)
        assert top_custom["converted"] == {"cgpa_10": 10.0, "percentage": 100.0, "gpa_4": 4.0}
        assert "10" in top_custom["formula_explanation"]

    def test_percentage_to_cgpa_10_and_gpa4(self):
        zero = convert_grade(0.0, from_scale="percentage")
        assert zero["converted"] == {"cgpa_10": 0.0, "percentage": 0.0, "gpa_4": 0.0}

        mid = convert_grade(76.0, from_scale="percentage", multiplier=9.5)
        assert mid["converted"]["cgpa_10"] == 8.0
        assert mid["converted"]["percentage"] == 76.0
        assert mid["converted"]["gpa_4"] == 3.2

        exact_95 = convert_grade(95.0, from_scale="percentage", multiplier=9.5)
        assert exact_95["converted"]["cgpa_10"] == 10.0
        assert exact_95["converted"]["gpa_4"] == 4.0

        # Boundary 100% clamps CGPA to 10.0 cleanly even under 9.5 multiplier
        full_pct = convert_grade(100.0, from_scale="percentage", multiplier=9.5)
        assert full_pct["converted"]["cgpa_10"] == 10.0
        assert full_pct["converted"]["gpa_4"] == 4.0

    def test_gpa_4_to_cgpa_10_and_percentage(self):
        zero = convert_grade(0.0, from_scale="gpa_4")
        assert zero["converted"] == {"cgpa_10": 0.0, "percentage": 0.0, "gpa_4": 0.0}

        sample = convert_grade(3.6, from_scale="gpa_4", multiplier=9.5)
        assert sample["converted"]["cgpa_10"] == 9.0
        assert sample["converted"]["percentage"] == 85.5
        assert sample["converted"]["gpa_4"] == 3.6

        full = convert_grade(4.0, from_scale="gpa_4", multiplier=10.0)
        assert full["converted"] == {"cgpa_10": 10.0, "percentage": 100.0, "gpa_4": 4.0}

    @pytest.mark.parametrize(
        "value,scale,mult,expected_fragment",
        [
            (-0.1, "cgpa_10", 9.5, "between 0 and 10"),
            (10.01, "cgpa_10", 9.5, "between 0 and 10"),
            (-1, "percentage", 9.5, "between 0 and 100"),
            (100.5, "percentage", 9.5, "between 0 and 100"),
            (-0.01, "gpa_4", 9.5, "between 0 and 4"),
            (4.1, "gpa_4", 9.5, "between 0 and 4"),
            (8.5, "cgpa_10", 0, "multiplier must be between"),
            (8.5, "cgpa_10", 25, "multiplier must be between"),
            ("abc", "cgpa_10", 9.5, "valid number"),
            ("", "percentage", 9.5, "enter a value"),
            (float("nan"), "gpa_4", 9.5, "finite number"),
            (8.0, "gpa_5", 9.5, "Unsupported grade scale"),
        ],
    )
    def test_invalid_inputs_raise_clear_messages(self, value, scale, mult, expected_fragment):
        with pytest.raises(GradeConversionError, match=expected_fragment):
            convert_grade(value, from_scale=scale, multiplier=mult)

    def test_profile_stores_value_with_scale_and_converts_display(self, isolated_grade_db):
        saved = save_student_profile(
            student_id="stu_grade_1",
            full_name="Kiran Patel",
            grade_value=3.6,
            grade_scale="gpa_4",
            cgpa_multiplier=9.0,
            db_path=isolated_grade_db,
        )
        assert saved["grade_value"] == 3.6
        assert saved["grade_scale"] == "gpa_4"
        assert saved["cgpa_multiplier"] == 9.0
        assert saved["cgpa"] == 9.0

        summary = format_profile_grade_summary(saved)
        assert summary is not None
        assert summary["converted"]["cgpa_10"] == 9.0
        assert summary["converted"]["percentage"] == 81.0
        assert summary["converted"]["gpa_4"] == 3.6

        conn = sqlite3.connect(isolated_grade_db)
        try:
            row = conn.execute(
                "SELECT cgpa, grade_value, grade_scale, cgpa_multiplier FROM student_profiles WHERE student_id = 'stu_grade_1'"
            ).fetchone()
            assert tuple(row) == (9.0, 3.6, "gpa_4", 9.0)
        finally:
            conn.close()

    def test_eligibility_validator_converts_alternative_scales(self):
        res = validate_student_academics({
            "cgpa": 3.4,
            "grade_scale": "gpa_4",
            "tenth_pct": 85.0,
            "twelfth_pct": 84.0,
            "backlogs": 0,
            "branch": "CSE",
        })
        assert res["cgpa"] == 8.5

        with pytest.raises(EligibilityValidationError, match="between 0 and 4"):
            validate_student_academics({
                "cgpa": 4.5,
                "grade_scale": "gpa_4",
                "tenth_pct": 85.0,
                "twelfth_pct": 84.0,
                "backlogs": 0,
                "branch": "CSE",
            })


class TestGradeConverterRoutes:
    """Integration tests for converter API, profile page, and eligibility checker."""

    def test_api_grade_converter_valid_and_invalid(self, client):
        ok_resp = client.post(
            "/api/grade-converter/convert",
            json={"value": 8.0, "from_scale": "cgpa_10", "multiplier": 9.5},
        )
        assert ok_resp.status_code == 200
        body = ok_resp.get_json()
        assert body["success"] is True
        assert body["converted"] == {"cgpa_10": 8.0, "percentage": 76.0, "gpa_4": 3.2}
        assert "9.5" in body["formula_explanation"]

        bad_resp = client.post(
            "/api/grade-converter/convert",
            json={"value": 4.5, "from_scale": "gpa_4"},
        )
        assert bad_resp.status_code == 400
        assert "between 0 and 4" in bad_resp.get_json()["error"]

    def test_profile_and_eligibility_pages_render_converter_widget_and_persist_scale(self, client):
        post_res = client.post(
            "/profile",
            data={
                "full_name": "Neha Verma",
                "email": "neha@example.com",
                "grade_scale": "percentage",
                "grade_value": "85.5",
                "cgpa_multiplier": "9.5",
                "backlogs": "0",
            },
            follow_redirects=True,
        )
        assert post_res.status_code == 200
        html = post_res.get_data(as_text=True)
        assert "CGPA, Percentage &amp; 4.0 GPA Converter" in html
        assert "University-specific" in html
        assert "9.00 / 10 CGPA" in html
        assert "3.60 / 4.0 GPA" in html

        elig_res = client.get("/eligibility-checker")
        assert elig_res.status_code == 200
        elig_html = elig_res.get_data(as_text=True)
        assert 'id="eligibilityGradeConverter"' in elig_html
        assert "University-specific (Default 9.5)" in elig_html
