import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.fake_ai_client import FakeAIClient

ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLE_RESUME_PATH = ROOT_DIR / "tests" / "fixtures" / "smoke_sample_resume.txt"

REQUIRED_RESULT_SECTIONS = (
    "resume_analysis",
    "job_match",
    "skill_gap",
    "learning_roadmap",
)


def _render_smoke_markdown_report(analysis_record: dict) -> str:
    """Renders a structured Markdown placement report from an analysis record."""
    results = analysis_record.get("results") or {}
    for sec in REQUIRED_RESULT_SECTIONS:
        if sec not in results:
            raise ValueError(f"Cannot generate report: missing section '{sec}'")

    ra = results["resume_analysis"]
    jm = results["job_match"]
    gaps = results["skill_gap"]
    roadmap = results["learning_roadmap"]

    lines = [
        f"# Placement Readiness Report — {analysis_record.get('company_name', 'General')}",
        "",
        "## 1. Readiness Scores",
        f"- **ATS Score**: {ra.get('ats_score', 0)}/100",
        f"- **Job Match**: {jm.get('match_percentage', 0)}%",
        "",
        "## 2. Resume Analysis Summary",
        str(ra.get("summary", "")),
        "",
        "## 3. Matched Skills",
        ", ".join(jm.get("matched_skills") or []) or "None",
        "",
        "## 4. Skill Gaps",
        ", ".join(g.get("skill", "") for g in gaps if isinstance(g, dict)) or "None",
        "",
        "## 5. Six-Week Learning Roadmap",
    ]
    for w in roadmap:
        lines.append(f"- **{w.get('week', 'Week')}**: {', '.join(w.get('topics') or [])}")

    return "\n".join(lines)


def _assert_report_has_key_sections(report_md: str) -> None:
    for heading in (
        "Placement Readiness Report",
        "Readiness Scores",
        "Resume Analysis Summary",
        "Matched Skills",
        "Skill Gaps",
        "Six-Week Learning Roadmap",
    ):
        if heading not in report_md:
            raise AssertionError(f"Generated report missing expected section: {heading}")


class TestE2EUploadToReportSmoke(unittest.TestCase):
    def test_sample_resume_is_fictional(self):
        text = SAMPLE_RESUME_PATH.read_text(encoding="utf-8")
        self.assertIn("@example.invalid", text)
        self.assertIn("555-0199", text)
        self.assertIn("Fictional Institute of Technology", text)

    def test_upload_analysis_to_report_smoke_offline_without_api_key(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "LLM_PROVIDER": "gemini"}, clear=False):
            resume_bytes = SAMPLE_RESUME_PATH.read_bytes()
            uploaded_stream = io.BytesIO(resume_bytes)
            resume_text = uploaded_stream.read().decode("utf-8")

            fake_ai = FakeAIClient()
            results = fake_ai.run_analysis(
                resume_text=resume_text,
                company_name="Northstar Labs",
                job_description="Backend Intern requiring Python, Flask, PostgreSQL, Docker, Kubernetes.",
            )

            self.assertEqual(fake_ai.calls, 1)
            for sec in REQUIRED_RESULT_SECTIONS:
                self.assertIn(sec, results)
            self.assertGreater(results["resume_analysis"]["ats_score"], 0)
            self.assertEqual(len(results["learning_roadmap"]), 6)

            analysis_record = {
                "id": "smoke-e2e-1",
                "company_name": "Northstar Labs",
                "results": results,
            }
            report_md = _render_smoke_markdown_report(analysis_record)
            _assert_report_has_key_sections(report_md)
            self.assertIn("81/100", report_md)
            self.assertIn("Kubernetes", report_md)

    def test_full_flask_upload_to_report_when_flask_installed(self):
        try:
            import flask  # noqa: F401
            from app import app
        except ImportError:
            self.skipTest("Flask/app dependencies not installed in this Python interpreter")

        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        fake_ai = FakeAIClient()

        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "RATE_LIMIT_ENABLED": "false"}, clear=False):
            with patch("utils.gemini.generate_json_response", side_effect=fake_ai.generate_json):
                with app.test_client() as client:
                    with client.session_transaction() as sess:
                        sess["user_id"] = "smoke-student-1"
                        sess["user_email"] = "jordan.example@example.invalid"

                    resp = client.post(
                        "/analyze",
                        data={
                            "resume": (io.BytesIO(SAMPLE_RESUME_PATH.read_bytes()), "smoke_sample_resume.txt"),
                            "company": "Northstar Labs",
                            "job_description": "Backend Intern requiring Python, Flask, PostgreSQL, Docker, Kubernetes.",
                            "privacy_consent": "true",
                        },
                        content_type="multipart/form-data",
                        follow_redirects=False,
                    )
                    self.assertIn(resp.status_code, (200, 302))
                    if resp.status_code == 302 and "/dashboard/" in resp.location:
                        analysis_id = resp.location.rstrip("/").split("/")[-1]
                        md_resp = client.get(f"/download/{analysis_id}/markdown")
                        self.assertEqual(md_resp.status_code, 200)
                        body = md_resp.data.decode("utf-8")
                        self.assertIn("Northstar Labs", body)
                        self.assertIn("Kubernetes", body)

    def test_breaking_analysis_or_report_makes_smoke_test_fail(self):
        resume_text = SAMPLE_RESUME_PATH.read_text(encoding="utf-8")

        # 1. Breaking analysis step (malformed JSON) fails
        broken_ai_json = FakeAIClient(break_mode="malformed_json")
        with self.assertRaises(ValueError):
            broken_ai_json.run_analysis(resume_text=resume_text)

        # 2. Breaking analysis step (missing sections) fails report generation
        broken_ai_sec = FakeAIClient(break_mode="missing_section")
        incomplete_results = broken_ai_sec.run_analysis(resume_text=resume_text)
        with self.assertRaises(ValueError):
            _render_smoke_markdown_report({"company_name": "Northstar Labs", "results": incomplete_results})

        # 3. Breaking report output fails section assertions
        with self.assertRaises(AssertionError):
            _assert_report_has_key_sections("# Placement Readiness Report\nIncomplete report")


if __name__ == "__main__":
    unittest.main()
