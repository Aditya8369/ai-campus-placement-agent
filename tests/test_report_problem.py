import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT_DIR = Path(__file__).resolve().parent.parent
REPORT_JS_PATH = ROOT_DIR / "static" / "js" / "report_problem.js"


class TestReportProblem(unittest.TestCase):
    def _run_node(self, script: str) -> dict:
        node_bin = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
        self.assertTrue(os.path.exists(node_bin), "Node.js is required to test report_problem.js")
        completed = subprocess.run(
            [node_bin, "-e", script],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(completed.stdout.strip())

    def test_report_js_exists_and_has_no_backend_calls(self):
        self.assertTrue(REPORT_JS_PATH.is_file(), "static/js/report_problem.js must exist")
        source = REPORT_JS_PATH.read_text(encoding="utf-8")
        self.assertNotIn("fetch(", source)
        self.assertNotIn("XMLHttpRequest", source)

    def test_generated_link_excludes_resume_and_personal_details(self):
        js_path_json = json.dumps(str(REPORT_JS_PATH))
        script = f"""
const rp = require({js_path_json});
const report = rp.buildIssueReport({{
  appVersion: "1.0.0",
  browser: "Chrome 120 on Windows",
  resumeText: "Aarav Sharma SECRET_RESUME_CONTENT +91 98765 43210",
  selectedOptions: {{
    theme: "dark",
    target_company: "Northstar Labs",
    resume_text: "MUST_NOT_APPEAR_IN_LINK",
    email: "aarav@example.com",
    phone: "9876543210"
  }},
  errorMessage: "Upload failed for candidate aarav@example.com phone +91 98765 43210 token AIzaSyDummyKey123456789012345"
}});
console.log(JSON.stringify(report));
"""
        report = self._run_node(script)
        url = report["url"]
        parsed = urlparse(url)
        params = parse_qs(parsed.query)

        self.assertEqual(parsed.netloc, "github.com")
        self.assertIn("/issues/new", parsed.path)

        # Preview matches link content exactly
        self.assertEqual(params["title"][0], report["title"])
        self.assertEqual(params["body"][0], report["body"])

        # No resume content or personal details in URL or body
        combined = url + "\n" + report["body"]
        self.assertNotIn("SECRET_RESUME_CONTENT", combined)
        self.assertNotIn("MUST_NOT_APPEAR_IN_LINK", combined)
        self.assertNotIn("aarav@example.com", combined)
        self.assertNotIn("9876543210", combined)
        self.assertNotIn("98765 43210", combined)
        self.assertNotIn("AIzaSyDummyKey", combined)

        # Required safe metadata is included
        self.assertIn("1.0.0", report["body"])
        self.assertIn("Chrome 120 on Windows", report["body"])
        self.assertIn("Northstar Labs", report["body"])
        self.assertIn("[REDACTED_EMAIL]", report["body"])
        self.assertIn("[REDACTED_PHONE]", report["body"])
        self.assertIn("[REDACTED_KEY]", report["body"])

    def test_templates_include_report_problem_button_and_script(self):
        for tpl_name in ("base.html", "index.html", "500.html"):
            content = (ROOT_DIR / "templates" / tpl_name).read_text(encoding="utf-8")
            self.assertIn('id="btnReportProblem"', content, f"{tpl_name} missing Report a problem button")
            self.assertIn("js/report_problem.js", content, f"{tpl_name} missing report_problem.js script")
            self.assertIn('name="app-version"', content, f"{tpl_name} missing app-version meta tag")


if __name__ == "__main__":
    unittest.main()
