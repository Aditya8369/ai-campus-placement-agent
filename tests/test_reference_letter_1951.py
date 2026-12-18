"""
Tests for Reference Letter Request Helper (#1951):
- Generates tailored email drafts for professor, internship_manager, and project_guide
- Requires and embeds a clear submission deadline in the draft
- Includes attachment checklist (resume, deadline, target role, highlights)
- Exposes editable draft fields and one-click clipboard copy in UI/JS
"""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class TestReferenceLetterComposer(unittest.TestCase):
    def test_generates_tailored_drafts_for_all_three_recipient_types(self) -> None:
        from utils.reference_letter_helper import compose_reference_letter_request

        prof_draft = compose_reference_letter_request({
            "recipient_type": "professor",
            "purpose": "higher_studies",
            "student_name": "Riya Sharma",
            "recipient_name": "Arvind Mehta",
            "target_role": "M.S. in Computer Science",
            "deadline": "2026-12-30",
            "context_detail": "CS301 Algorithms",
        })
        self.assertIn("Dear Professor Arvind Mehta,", prof_draft["body"])
        self.assertIn("CS301 Algorithms", prof_draft["body"])
        self.assertIn("Deadline: 2026-12-30", prof_draft["body"])
        self.assertIn("Deadline: 2026-12-30", prof_draft["subject"])
        self.assertIn("M.S. in Computer Science", prof_draft["full_draft"])

        mgr_draft = compose_reference_letter_request({
            "recipient_type": "internship_manager",
            "purpose": "job",
            "student_name": "Riya Sharma",
            "recipient_name": "Karan Verma",
            "target_role": "Backend Engineer",
            "deadline": "2027-01-10",
            "context_detail": "Summer Backend Internship on the Billing team",
        })
        self.assertIn("Dear Karan Verma,", mgr_draft["body"])
        self.assertIn("supervision during my Summer Backend Internship", mgr_draft["body"])
        self.assertIn("Deadline: 2027-01-10", mgr_draft["body"])

        guide_draft = compose_reference_letter_request({
            "recipient_type": "project_guide",
            "purpose": "job",
            "student_name": "Riya Sharma",
            "recipient_name": "Neha Iyer",
            "target_role": "Software Development Engineer",
            "deadline": "2027-01-15",
            "context_detail": "Smart Campus Placement Portal",
        })
        self.assertIn("Dear Neha Iyer,", guide_draft["body"])
        self.assertIn("mentoring me on Smart Campus Placement Portal", guide_draft["body"])
        self.assertIn("Deadline: 2027-01-15", guide_draft["body"])

        # Tailored drafts differ meaningfully per recipient type
        self.assertNotEqual(prof_draft["body"], mgr_draft["body"])
        self.assertNotEqual(mgr_draft["body"], guide_draft["body"])

        # Includes attachment checklist with resume, deadline, and target role
        checklist_ids = {item["id"] for item in prof_draft["checklist"]}
        self.assertTrue({"attach_resume", "clear_deadline", "target_role"}.issubset(checklist_ids))

    def test_missing_deadline_or_required_fields_rejected(self) -> None:
        from utils.reference_letter_helper import ReferenceLetterError, compose_reference_letter_request

        with self.assertRaises(ReferenceLetterError):
            compose_reference_letter_request({
                "recipient_type": "professor",
                "student_name": "Riya Sharma",
                "target_role": "Backend Engineer",
                "deadline": "",
            })

        with self.assertRaises(ReferenceLetterError):
            compose_reference_letter_request({
                "recipient_type": "invalid_type",
                "student_name": "Riya Sharma",
                "target_role": "Backend Engineer",
                "deadline": "2026-12-30",
            })


class TestReferenceLetterUIAndWiring(unittest.TestCase):
    def test_template_js_and_blueprint_provide_deadline_editable_fields_and_copy(self) -> None:
        html = (REPO_ROOT / "templates" / "reference_letter.html").read_text(encoding="utf-8")
        js = (REPO_ROOT / "static" / "js" / "reference_letter.js").read_text(encoding="utf-8")
        bp = (REPO_ROOT / "blueprints" / "reference_letter.py").read_text(encoding="utf-8")
        init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")

        self.assertIn('id="refRecipientType"', html)
        self.assertIn('id="refDeadlineInput"', html)
        self.assertIn('id="refDraftSubject"', html)
        self.assertIn('id="refDraftBody"', html)
        self.assertIn('id="btnCopyReferenceDraft"', html)
        self.assertIn("What to Attach Before Sending", html)

        self.assertIn("/api/reference-letter/compose", js)
        self.assertIn("btnCopyReferenceDraft", js)
        self.assertIn("navigator.clipboard", js)
        self.assertIn('execCommand("copy")', js)

        self.assertIn("/reference-letter", bp)
        self.assertIn("/api/reference-letter/templates", bp)
        self.assertIn("/api/reference-letter/compose", bp)
        self.assertIn("reference_letter_bp", init_src)
        self.assertIn("/reference-letter", index_html)


if __name__ == "__main__":
    unittest.main()
