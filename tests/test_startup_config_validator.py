from contextlib import redirect_stdout
import io
from pathlib import Path
import unittest

from utils.startup_config_validator import (
    SETTING_SPECS,
    StartupConfigError,
    print_startup_config_table,
    validate_startup_config,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class StartupConfigValidatorTests(unittest.TestCase):
    def test_valid_configuration_succeeds_and_never_prints_secrets(self):
        secret_api_key = "AIzaSySecretKeyValue987654321"
        secret_flask = "super-secret-flask-key-12345"
        secret_smtp = "smtp-password-secret-999"
        secret_sentry = "https://secret-sentry-dsn@example.com/1"

        env = {
            "FLASK_ENV": "production",
            "FLASK_SECRET_KEY": secret_flask,
            "AI_PROVIDER": "gemini",
            "GEMINI_API_KEY": secret_api_key,
            "MAX_UPLOAD_SIZE_MB": "10",
            "GEMINI_REQUEST_TIMEOUT": "25",
            "GEMINI_RETRY_ATTEMPTS": "2",
            "MIN_PDF_TEXT_CHARS": "120",
            "ANALYSIS_CACHE_TTL_HOURS": "12",
            "SMTP_PASSWORD": secret_smtp,
            "SENTRY_DSN": secret_sentry,
        }
        report = validate_startup_config(env, strict_required=True, raise_on_error=True)
        self.assertTrue(report["valid"])
        self.assertTrue(report["ai_features_enabled"])
        self.assertIsNone(report["ai_disabled_banner"])

        buf = io.StringIO()
        with self.assertLogs("utils.startup_config_validator", level="INFO") as cm:
            with redirect_stdout(buf):
                table = print_startup_config_table(report)

        combined_output = table + "\n" + buf.getvalue() + "\n" + "\n".join(cm.output)
        for secret in (secret_api_key, secret_flask, secret_smtp, secret_sentry):
            self.assertNotIn(secret, combined_output)
        self.assertIn("*** (redacted)", combined_output)

    def test_missing_optional_api_key_disables_ai_with_banner_without_crashing(self):
        env = {
            "FLASK_SECRET_KEY": "valid-secret",
            "AI_PROVIDER": "gemini",
        }
        report = validate_startup_config(env, strict_required=True, raise_on_error=True)
        self.assertTrue(report["valid"])
        self.assertFalse(report["ai_features_enabled"])
        self.assertIsNotNone(report["ai_disabled_banner"])
        self.assertIn("GEMINI_API_KEY", report["ai_disabled_banner"])

    def test_missing_required_secret_fails_fast_with_clear_message(self):
        env = {
            "FLASK_ENV": "production",
            "AI_PROVIDER": "gemini",
            "GEMINI_API_KEY": "AIzaValidKey123",
        }
        with self.assertRaises(StartupConfigError) as ctx:
            validate_startup_config(env, strict_required=True, raise_on_error=True)
        self.assertIn("FLASK_SECRET_KEY", str(ctx.exception))

    def test_invalid_numeric_and_provider_settings_fail_fast(self):
        env = {
            "FLASK_SECRET_KEY": "valid-secret",
            "AI_PROVIDER": "invalid_provider",
            "MAX_UPLOAD_SIZE_MB": "not_a_number",
            "GEMINI_REQUEST_TIMEOUT": "-5",
        }
        report = validate_startup_config(env, strict_required=True, raise_on_error=False)
        self.assertFalse(report["valid"])
        statuses = {row["name"]: row["status"] for row in report["rows"]}
        self.assertEqual(statuses["AI_PROVIDER"], "invalid")
        self.assertEqual(statuses["MAX_UPLOAD_SIZE_MB"], "invalid")
        self.assertEqual(statuses["GEMINI_REQUEST_TIMEOUT"], "invalid")

        with self.assertRaises(StartupConfigError):
            validate_startup_config(env, strict_required=True, raise_on_error=True)

    def test_readme_templates_and_app_startup_integration(self):
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        for spec in SETTING_SPECS:
            self.assertIn(spec.name, readme)

        base_html = (REPO_ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertIn('id="aiDisabledBanner"', base_html)

        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="aiDisabledBanner"', index_html)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("validate_startup_config", routes_init)
        self.assertIn("print_startup_config_table", routes_init)


if __name__ == "__main__":
    unittest.main()
