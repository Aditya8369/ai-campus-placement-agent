import io
import logging
from unittest.mock import patch

from agents.coordinator import CoordinatorAgent
from app import app
from utils.logger import (
    PrivacyAndContextLogFilter,
    bind_log_context,
    clear_log_context,
    configure_logging,
    get_logger,
    redact_sensitive_text,
)


def test_log_level_controlled_by_environment_variable(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "ERROR")
    stream = io.StringIO()

    configure_logging(level=None)
    root = logging.getLogger()
    for h in root.handlers:
        h.stream = stream

    test_logger = get_logger("tests.level_check")
    test_logger.debug("debug message should be hidden")
    test_logger.info("info message should be hidden")
    test_logger.warning("warning message should be hidden")
    test_logger.error("error message should appear")

    output = stream.getvalue()
    assert "debug message" not in output
    assert "info message" not in output
    assert "warning message" not in output
    assert "error message should appear" in output


def test_redacts_emails_phones_api_keys_and_resume_text():
    raw_msg = (
        "Candidate rahul.sharma@example.com (+91 9876543210) failed with "
        "api_key=AIzaSyDummySecretKey1234567890ABCDEF and Authorization: Bearer tok_secret_999"
    )
    sanitized = redact_sensitive_text(raw_msg)
    assert "rahul.sharma@example.com" not in sanitized
    assert "9876543210" not in sanitized
    assert "AIzaSyDummySecretKey1234567890ABCDEF" not in sanitized
    assert "tok_secret_999" not in sanitized
    assert "[REDACTED_EMAIL]" in sanitized
    assert "[REDACTED_PHONE]" in sanitized
    assert "[REDACTED_API_KEY]" in sanitized

    # Long resume text block must be completely suppressed
    long_resume = (
        "Candidate Resume Text:\nJohn Doe | B.E. Computer Engineering\n"
        + ("Developed microservices in Python and SQL. " * 10)
    )
    assert redact_sensitive_text(long_resume) == "[REDACTED_RESUME_CONTENT]"


def test_analysis_logs_attach_request_and_session_ids_and_never_log_resume(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    stream = io.StringIO()
    configure_logging(level="INFO")
    root = logging.getLogger()
    for h in root.handlers:
        h.stream = stream

    bind_log_context(
        request_id="req-abc123",
        session_id="sess-xyz789",
        analysis_id="ana-555",
    )

    secret_resume = "TOP_SECRET_CANDIDATE_RESUME_TEXT_DO_NOT_LOG_ANYWHERE"
    coordinator = CoordinatorAgent()

    try:
        with patch(
            "agents.coordinator.generate_structured_json",
            return_value={"ats_score": 87},
        ):
            coordinator.run(
                user_id="sess-xyz789",
                resume_text=secret_resume,
                selected_options={"company_name": "Google", "target_role": "SDE-1"},
                bypass_cache=True,
                analysis_id="ana-555",
            )
    finally:
        clear_log_context()

    logs = stream.getvalue()
    assert logs.strip()
    for line in logs.strip().splitlines():
        assert "req=req-abc123" in line
        assert "sess=sess-xyz789" in line
        assert "analysis=ana-555" in line
        assert secret_resume not in line


def test_flask_request_attaches_request_and_session_ids_to_logs(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    stream = io.StringIO()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    configure_logging(app, level="INFO")
    for h in logging.getLogger().handlers:
        h.stream = stream

    client = app.test_client()
    secret_resume = "UNIQUE_SECRET_RESUME_BODY_998877"

    with patch(
        "agents.coordinator.generate_structured_json",
        return_value={"ats_score": 85},
    ):
        resp = client.post(
            "/analyze",
            headers={"X-Request-ID": "req-custom-001"},
            data={
                "resume_text": secret_resume,
                "company_name": "Microsoft",
                "target_role": "SDE",
            },
        )

    assert resp.status_code in (200, 302)
    assert resp.headers.get("X-Request-ID") == "req-custom-001"

    log_lines = [
        line for line in stream.getvalue().splitlines() if "req=req-custom-001" in line
    ]
    assert len(log_lines) >= 2
    for line in log_lines:
        assert "sess=sess-" in line
        assert secret_resume not in line
