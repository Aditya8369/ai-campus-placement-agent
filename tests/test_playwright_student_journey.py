"""
Playwright End-to-End Browser Integration Tests (#858, #2326)
=============================================================
Tests the complete real student browser path end-to-end:
1. Register & log in cleanly.
2. Upload a sample resume PDF, consent, and trigger analysis.
3. Verify the analysis executes through the configured deterministic AI stub
   (`LLM_PROVIDER=stub`, `AI_STUB_ENABLED=true`) and displays dashboard results.
4. Download the generated placement reports (PDF, Markdown, JSON) in the browser
   and validate downloaded file contents without `sleep` calls.
5. Open mock interview session and log out cleanly.
"""

import json
import os
import re
import tempfile
import threading
from pathlib import Path
import pytest

# Skip gracefully if playwright is not installed in standard unit test environments
pytest.importorskip("playwright")

from playwright.sync_api import Page, expect
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from werkzeug.serving import make_server

import config
from db.migrations import init_db as initialize_database
from routes import create_app


@pytest.fixture
def sample_resume_pdf(tmp_path):
    """Generates a valid, readable sample resume PDF file for test uploads."""
    pdf_path = tmp_path / "jane_doe_resume.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=letter)
    c.drawString(100, 750, "Jane Doe - Software Engineer")
    c.drawString(100, 730, "Email: jane.doe.e2e@example.com | Phone: 123-456-7890")
    c.drawString(100, 710, "Education: Bachelor of Technology in Computer Science, GPA 8.9")
    c.drawString(100, 690, "Technical Skills: Python, Flask, SQL, PostgreSQL, REST APIs, Git, Algorithms")
    c.drawString(100, 670, "Projects: AI Placement Agent - Built full-stack web application with SQLite.")
    c.drawString(100, 650, "Experience: Software Intern - Designed microservice endpoints and automated tests.")
    c.save()
    return str(pdf_path)


@pytest.fixture
def live_server_url(tmp_path, monkeypatch, sample_coordinator_json):
    """
    Spins up a live Werkzeug HTTP server configured for deterministic offline AI stubbing.
    Uses isolated temp SQLite DB, upload/report directories, and zero polling sleeps.
    """
    temp_db_path = tmp_path / "playwright_e2e.db"
    upload_dir = tmp_path / "uploads"
    report_dir = tmp_path / "reports"
    upload_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    stub_payload = json.dumps(sample_coordinator_json)

    # Configure isolated environment & replace AI client via configuration (no monkeypatching of get_gemini_client)
    monkeypatch.setenv("DATABASE_PATH", str(temp_db_path))
    monkeypatch.setenv("UPLOAD_FOLDER", str(upload_dir))
    monkeypatch.setenv("REPORT_FOLDER", str(report_dir))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("LLM_PROVIDER", "stub")
    monkeypatch.setenv("AI_PROVIDER", "stub")
    monkeypatch.setenv("AI_STUB_ENABLED", "true")
    monkeypatch.setenv("AI_STUB_RESPONSE", stub_payload)
    monkeypatch.setenv("FLASK_SECRET_KEY", "test-playwright-secret-key-12345678901234567890")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    monkeypatch.setenv("CAPTCHA_PROVIDER", "")
    monkeypatch.setenv("CAPTCHA_SITE_KEY", "")
    monkeypatch.setenv("CAPTCHA_SECRET_KEY", "")

    monkeypatch.setattr(config, "DATABASE_PATH", temp_db_path)
    monkeypatch.setattr(config, "UPLOAD_FOLDER", upload_dir)
    monkeypatch.setattr(config, "REPORT_FOLDER", report_dir)
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(config, "LLM_PROVIDER", "stub")
    monkeypatch.setattr(config, "AI_PROVIDER", "stub")
    monkeypatch.setattr(config, "AI_STUB_ENABLED", True)
    monkeypatch.setattr(config, "AI_STUB_RESPONSE", stub_payload)
    if hasattr(config, "Config"):
        monkeypatch.setattr(config.Config, "DATABASE_PATH", str(temp_db_path))
        monkeypatch.setattr(config.Config, "UPLOAD_FOLDER", str(upload_dir))
        monkeypatch.setattr(config.Config, "REPORT_FOLDER", str(report_dir))
        monkeypatch.setattr(config.Config, "LLM_PROVIDER", "stub")
        monkeypatch.setattr(config.Config, "AI_PROVIDER", "stub")
        monkeypatch.setattr(config.Config, "AI_STUB_ENABLED", True)
        monkeypatch.setattr(config.Config, "AI_STUB_RESPONSE", stub_payload)

    initialize_database(str(temp_db_path))

    app = create_app({
        "TESTING": False,
        "TESTING_BYPASS_VERIFICATION": True,
        "WTF_CSRF_ENABLED": False,
        "ENFORCE_LOGIN_IN_TESTS": True,
        "SERVER_NAME": None,
        "LLM_PROVIDER": "stub",
        "AI_PROVIDER": "stub",
        "AI_STUB_ENABLED": True,
        "AI_STUB_RESPONSE": stub_payload,
    })

    # Port 0 binds & listens synchronously inside make_server before serve_forever starts
    server = make_server("127.0.0.1", 0, app, threaded=True)
    port = server.server_port
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server_thread.join(timeout=3)
        if temp_db_path.exists():
            try:
                os.remove(temp_db_path)
            except OSError:
                pass


def test_playwright_complete_student_journey(live_server_url, sample_resume_pdf, tmp_path, page: Page):
    """
    End-to-end browser journey test verifying:
    1. Account Registration (/register)
    2. Authentication & Session Login (/login)
    3. Resume Upload & Placement Analysis with config-driven AI stub (/)
    4. Candidate Dashboard Result Display (/dashboard/<id>)
    5. Report Downloads in PDF, Markdown, and JSON formats (/download/<id>*)
    6. Interactive Mock Interview Session (/interview/<id>)
    7. Session Termination (/logout)
    """
    # Step 1: Register a new student account
    page.goto(f"{live_server_url}/register")
    expect(page.locator("h2")).to_contain_text("Create Account")

    test_name = "Jane Doe"
    test_email = "jane.doe.e2e@example.com"
    test_password = "SecureStudentPass123!"

    page.fill("#regName", test_name)
    page.fill("#regEmail", test_email)
    page.fill("#regPassword", test_password)
    page.fill("#regCollege", "National Institute of Technology")
    page.check("#acceptTerms")
    page.click("button[type='submit']")

    page.wait_for_url("**/login**", timeout=10000)
    expect(page.locator("body")).to_contain_text("Registration successful")

    # Step 2: Log in with registered credentials
    page.fill("#loginEmail", test_email)
    page.fill("#loginPassword", test_password)
    page.click("button[type='submit']")

    page.wait_for_url(lambda url: "/login" not in url, timeout=10000)
    expect(page.locator("body")).to_contain_text("Jane Doe")

    # Step 3: Upload sample resume & submit analysis using stubbed AI config
    page.set_input_files("#resumeInput", sample_resume_pdf)
    page.select_option("#companySelect", "Google")
    page.check("#privacyConsentCheck")

    page.click("#btnSubmitAnalysis")
    expect(page.get_by_role("dialog", name="Review your placement analysis")).to_be_visible()
    page.click("#btnConfirmAnalysisReview")

    # Step 4: Verify dashboard displays analysis results cleanly
    dashboard_url_pattern = re.compile(r"/dashboard/[a-f0-9\-]+")
    page.wait_for_url(dashboard_url_pattern, timeout=25000)
    expect(page.locator("#dashboardContainer")).to_be_visible()
    expect(page.locator("body")).to_contain_text("Google")
    expect(page.locator("body")).to_contain_text("ATS")

    # Step 5: Download reports (PDF, Markdown, and JSON) and verify payloads
    with page.expect_download() as pdf_download_info:
        page.locator("a.btn-custom-primary[href^='/download/']").first.click()
    pdf_download = pdf_download_info.value
    assert pdf_download.suggested_filename.endswith(".pdf")
    pdf_out = tmp_path / pdf_download.suggested_filename
    pdf_download.save_as(str(pdf_out))
    pdf_bytes = pdf_out.read_bytes()
    assert len(pdf_bytes) > 500
    assert pdf_bytes.startswith(b"%PDF-")

    with page.expect_download() as md_download_info:
        page.locator("#btnDownloadMarkdownNav").click()
    md_download = md_download_info.value
    assert md_download.suggested_filename.endswith(".md")
    md_out = tmp_path / md_download.suggested_filename
    md_download.save_as(str(md_out))
    md_text = md_out.read_text(encoding="utf-8")
    assert "Google" in md_text

    with page.expect_download() as json_download_info:
        page.locator("#btnDownloadJsonNav").click()
    json_download = json_download_info.value
    assert json_download.suggested_filename.endswith(".json")
    json_out = tmp_path / json_download.suggested_filename
    json_download.save_as(str(json_out))
    parsed_report = json.loads(json_out.read_text(encoding="utf-8"))
    assert parsed_report

    # Step 6: Start mock interview session
    interview_link = page.locator("a[href*='/interview/']").first
    expect(interview_link).to_be_visible()
    interview_link.click()

    interview_url_pattern = re.compile(r"/interview/[a-f0-9\-]+")
    page.wait_for_url(interview_url_pattern, timeout=15000)
    expect(page.locator("body")).to_contain_text("Interview")

    # Step 7: Log out cleanly
    page.goto(f"{live_server_url}/logout")
    page.wait_for_url(lambda url: "/login" in url or url.rstrip("/") == live_server_url or url.endswith("/dashboard"), timeout=10000)
    expect(page.locator("body")).to_contain_text("logged out")
