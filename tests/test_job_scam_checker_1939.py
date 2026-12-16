"""Tests for Issue #1939: rule-based job offer scam & phishing checker."""

import sys
import tempfile
import types
import unittest
from pathlib import Path

try:
    import dotenv  # noqa: F401
except ImportError:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

from utils.job_scam_checker import (
    analyze_job_scam_risk,
    list_saved_scam_checks,
    save_scam_check_result,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestJobScamChecker(unittest.TestCase):
    def test_empty_input_rejected_cleanly(self):
        res = analyze_job_scam_risk("   ")
        self.assertFalse(res["ok"])
        self.assertFalse(res["stored"])
        self.assertFalse(res["ai_used"])

    def test_five_distinct_scam_patterns_detected(self):
        # 1. Upfront registration fee + Gmail HR
        scam_fee = (
            "Congratulations! TCS HR hiring selected your resume. "
            "Pay Rs 1500 registration fee via UPI to confirm your slot and email tcs.hr.team@gmail.com."
        )
        r1 = analyze_job_scam_risk(scam_fee)
        self.assertEqual(r1["risk_level"], "high")
        ids1 = {f["id"] for f in r1["flags"]}
        self.assertIn("upfront_fee", ids1)
        self.assertIn("free_mail_sender", ids1)

        # 2. Sensitive document / KYC phishing + refundable laptop deposit
        scam_kyc = (
            "Urgent onboarding from Infosys HR: send your Aadhaar card, PAN card, and bank account number "
            "plus a refundable deposit of Rs 2000 for laptop kit before joining."
        )
        r2 = analyze_job_scam_risk(scam_kyc)
        self.assertEqual(r2["risk_level"], "high")
        ids2 = {f["id"] for f in r2["flags"]}
        self.assertIn("sensitive_documents", ids2)
        self.assertIn("upfront_fee", ids2)

        # 3. Artificial urgency + WhatsApp/no-interview lure + missing company details
        scam_urgency = (
            "Hurry! Only 3 slots left for direct joining without interview. "
            "Ping on WhatsApp group t.me/fastjobnow and reply immediately today only."
        )
        r3 = analyze_job_scam_risk(scam_urgency)
        self.assertIn(r3["risk_level"], ("medium", "high"))
        ids3 = {f["id"] for f in r3["flags"]}
        self.assertIn("urgency", ids3)
        self.assertIn("missing_company_details", ids3)

        # 4. Unrealistic daily pay task scam + free mail
        scam_pay = (
            "Work from home 1-2 hours daily and earn Rs 5000 per day with 100% job guarantee! "
            "Contact recruiter.tasks@yahoo.com on Telegram."
        )
        r4 = analyze_job_scam_risk(scam_pay)
        self.assertEqual(r4["risk_level"], "high")
        ids4 = {f["id"] for f in r4["flags"]}
        self.assertIn("unrealistic_pay", ids4)
        self.assertIn("free_mail_sender", ids4)

        # 5. Phishing link via shortener demanding OTP + missing corporate details
        scam_otp = (
            "Confirm your shortlist within 2 hours at bit.ly/joboffer99 and enter the OTP "
            "sent to your phone to claim instant offer letter."
        )
        r5 = analyze_job_scam_risk(scam_otp)
        self.assertEqual(r5["risk_level"], "high")
        ids5 = {f["id"] for f in r5["flags"]}
        self.assertIn("sensitive_documents", ids5)
        self.assertIn("urgency", ids5)
        self.assertIn("missing_company_details", ids5)

        for r in (r1, r2, r3, r4, r5):
            self.assertFalse(r["ai_used"])
            self.assertFalse(r["stored"])
            self.assertTrue(r["safe_reporting"])
            for flag in r["flags"]:
                self.assertTrue(flag["explanation"])

    def test_three_legitimate_messages_classified_low_risk(self):
        # 1. Corporate recruiter invite with official domain and structured rounds
        legit_1 = (
            "Hello Candidate, we reviewed your application for Software Development Engineer at "
            "Razorpay Software Pvt Ltd. Round 1 is a 60-minute online HackerRank assessment scheduled "
            "via https://razorpay.com/jobs. Questions? Reach campus-hiring@razorpay.com."
        )
        # 2. Normal internship compensation with verified company portal
        legit_2 = (
            "Zoho Corporation is hiring Summer Engineering Interns (stipend INR 35,000/month, Bangalore). "
            "Selection includes a coding round and two technical interviews. Apply on careers.zoho.com."
        )
        # 3. Campus placement cell notice
        legit_3 = (
            "Acme Systems Technologies will conduct pre-placement talks on Friday at 10 AM followed by "
            "an aptitude test and technical interview. Full job description at https://acmesystems.io/careers."
        )

        for msg in (legit_1, legit_2, legit_3):
            res = analyze_job_scam_risk(msg)
            self.assertTrue(res["ok"])
            self.assertEqual(res["risk_level"], "low", f"Unexpected flags: {res['flags']}")
            self.assertEqual(res["flag_count"], 0)
            self.assertFalse(res["ai_used"])
            self.assertFalse(res["stored"])

    def test_opt_in_save_and_optional_ai_explanation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = str(Path(tmpdir) / "scam_checks.db")
            msg = "Urgent! Pay Rs 999 registration fee to hr@gmail.com within 2 hours."
            res = analyze_job_scam_risk(
                msg,
                ai_explainer=lambda _m, flags, lvl: f"Optional AI summary: {len(flags)} flags ({lvl}).",
            )
            self.assertTrue(res["ai_used"])
            self.assertIn("Optional AI summary", res["ai_explanation"])
            # Nothing saved automatically
            self.assertEqual(list_saved_scam_checks("student_9", db_path=db_path), [])

            rec_id = save_scam_check_result("student_9", msg, res, db_path=db_path)
            self.assertTrue(rec_id.startswith("scam-"))
            saved = list_saved_scam_checks("student_9", db_path=db_path)
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0]["id"], rec_id)
            self.assertEqual(saved[0]["risk_level"], res["risk_level"])

    def test_routes_template_and_navigation_wiring(self):
        jobs_py = (REPO_ROOT / "routes" / "jobs.py").read_text(encoding="utf-8")
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        tpl = (REPO_ROOT / "templates" / "job_scam_checker.html").read_text(encoding="utf-8")
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")

        self.assertIn('"/job-scam-checker"', jobs_py)
        self.assertIn('"/api/job-scam-checker/analyze"', jobs_py)
        self.assertIn('"job_scam_checker_view"', routes_init)
        self.assertIn('id="scamMessageInput"', tpl)
        self.assertIn('id="saveResultOptIn"', tpl)
        self.assertIn("cybercrime.gov.in", tpl)
        self.assertIn("/job-scam-checker", index_html)


if __name__ == "__main__":
    unittest.main()
