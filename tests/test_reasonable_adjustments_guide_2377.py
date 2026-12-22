"""
Tests for Reasonable Adjustments Guide & Diagnosis-Free Email Builder (#2377).
"""

from pathlib import Path
import re
import unittest

from utils.reasonable_adjustments_service import (
    build_adjustment_email_draft,
    load_adjustments_guide,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

try:
    from jinja2 import Environment

    _HAS_JINJA2 = True
except Exception:
    _HAS_JINJA2 = False

try:
    from app import app

    _HAS_FLASK_APP = True
except Exception as exc:
    _HAS_FLASK_APP = False
    _FLASK_ERR = str(exc)


class TestReasonableAdjustmentsService(unittest.TestCase):
    def test_catalog_covers_required_adjustments_and_optional_disclosure(self):
        guide = load_adjustments_guide()
        ids = {item["id"] for item in guide["common_adjustments"]}
        for required_id in ("extra_time", "screen_reader", "accessible_venue", "sign_interpreter"):
            self.assertIn(required_id, ids)

        principle_text = " ".join(
            f"{p.get('title', '')} {p.get('summary', '')}" for p in guide["disclosure_principles"]
        ).lower()
        self.assertIn("optional", principle_text)
        self.assertIn("diagnosis", principle_text)
        self.assertIn("stored", principle_text)

    def test_email_draft_built_from_selected_needs_without_diagnosis_or_storage(self):
        draft = build_adjustment_email_draft(
            ["extra_time", "screen_reader", "sign_interpreter"],
            recipient_name="Priya",
            company_name="Nimbus Labs",
            role_title="Backend Engineer",
            interview_stage="online coding assessment",
            student_name="Asha",
        )
        self.assertFalse(draft["disclosure_required"])
        self.assertFalse(draft["stored"])
        self.assertEqual(draft["selected_ids"], ["extra_time", "screen_reader", "sign_interpreter"])
        self.assertIn("Request for Interview Adjustment - Backend Engineer - Nimbus Labs", draft["subject"])
        self.assertIn("Dear Priya,", draft["body"])
        self.assertIn("extended time", draft["body"])
        self.assertIn("screen-reader", draft["body"])
        self.assertIn("sign-language interpreter", draft["body"])
        self.assertIn("Asha", draft["body"])
        # Ensure no medical-condition or diagnosis language is demanded
        self.assertNotIn("doctor", draft["body"].lower())
        self.assertNotIn("medical certificate", draft["body"].lower())

    def test_fallback_draft_when_no_checkbox_selected(self):
        draft = build_adjustment_email_draft([])
        self.assertEqual(draft["selected_ids"], [])
        self.assertIn("Request for Interview Adjustment", draft["subject"])
        self.assertIn("practical format or access adjustment", draft["body"])


class TestReasonableAdjustmentsAccessibilityAndPrivacy(unittest.TestCase):
    def test_template_states_optional_disclosure_and_has_accessible_controls(self):
        html = (REPO_ROOT / "templates" / "adjustments_guide.html").read_text(encoding="utf-8")

        self.assertIn("<main", html)
        self.assertIn("Disclosure Is Optional", html)
        self.assertIn("No medical details stored by default", html)
        self.assertIn("<fieldset", html)
        self.assertIn("<legend", html)
        self.assertIn('aria-live="polite"', html)
        self.assertIn("visually-hidden-focusable", html)

        # Every labeled input/select/textarea has a matching `for=` label
        control_ids = (
            "recipientNameInput",
            "interviewStageSelect",
            "companyNameInput",
            "roleTitleInput",
            "studentNameInput",
            "practicalNoteInput",
            "emailSubjectInput",
            "emailBodyTextarea",
        )
        for cid in control_ids:
            self.assertRegex(html, rf'<label[^>]+for="{cid}"')
            self.assertRegex(html, rf'id="{cid}"')

        # Ensure there is an editable subject input and editable body textarea
        self.assertNotIn('id="emailBodyTextarea" readonly', html)
        self.assertIsNone(re.search(r'<textarea[^>]*id="emailBodyTextarea"[^>]*readonly', html))

    def test_client_script_does_not_persist_medical_details_to_storage_or_backend(self):
        js_src = (REPO_ROOT / "static" / "js" / "reasonable_adjustments.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("function composeAdjustmentEmail", js_src)
        self.assertNotIn("localStorage", js_src)
        self.assertNotIn("sessionStorage", js_src)
        self.assertNotIn("fetch(", js_src)
        self.assertNotIn("XMLHttpRequest", js_src)

    def test_blueprint_registered_in_routes_init(self):
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("from blueprints.reasonable_adjustments import reasonable_adjustments_bp", routes_init)
        self.assertIn("app.register_blueprint(reasonable_adjustments_bp)", routes_init)

    @unittest.skipUnless(_HAS_JINJA2, "jinja2 not installed")
    def test_template_parses_cleanly_in_jinja2(self):
        env = Environment()
        env.parse((REPO_ROOT / "templates" / "adjustments_guide.html").read_text(encoding="utf-8"))

    @unittest.skipUnless(
        _HAS_FLASK_APP,
        f"Flask runtime unavailable locally: {_FLASK_ERR if not _HAS_FLASK_APP else ''}",
    )
    def test_adjustments_guide_route_and_stateless_api(self):
        app.config["TESTING"] = True
        with app.test_client() as client:
            resp = client.get("/adjustments-guide")
            self.assertEqual(resp.status_code, 200)
            self.assertIn(b"Disclosure Is Optional", resp.data)
            self.assertIn(b"No medical details stored by default", resp.data)

            api_resp = client.post(
                "/api/adjustments-guide/draft",
                json={
                    "selected_needs": ["accessible_venue", "extra_time"],
                    "company_name": "CivicTech",
                },
            )
            self.assertEqual(api_resp.status_code, 200)
            data = api_resp.get_json()
            self.assertTrue(data["success"])
            self.assertFalse(data["stored"])
            self.assertFalse(data["disclosure_required"])
            self.assertIn("CivicTech", data["subject"])


if __name__ == "__main__":
    unittest.main()
