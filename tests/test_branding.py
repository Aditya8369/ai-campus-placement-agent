"""
Tests for White-Label College Branding Configuration, Contrast Validation,
Path Safety, Email Branding, and Template Integration (#991).
"""

from __future__ import annotations

import json

from utils.branding_service import (
    DEFAULT_FOOTER_TEXT,
    DEFAULT_PRIMARY_COLOR,
    DEFAULT_PRODUCT_NAME,
    MIN_CONTRAST_RATIO,
    contrast_ratio,
    load_branding_config,
    reload_branding_config,
    validate_logo_path,
    validate_primary_color,
)


class TestBrandingConfigurationLoader:
    def test_defaults_when_no_env_or_file(self, tmp_path):
        cfg = load_branding_config(
            config_path=None,
            env={},
            static_dir=tmp_path,
        )
        assert cfg["product_name"] == DEFAULT_PRODUCT_NAME
        assert cfg["primary_color"] == DEFAULT_PRIMARY_COLOR
        assert cfg["footer_text"] == DEFAULT_FOOTER_TEXT
        assert cfg["logo_path"] is None
        assert cfg["contrast_ratio"] >= MIN_CONTRAST_RATIO
        assert cfg["color_adjusted"] is False
        assert cfg["warnings"] == []

    def test_loads_from_json_file_and_env_overrides_file(self, tmp_path):
        static_dir = tmp_path / "static"
        icons_dir = static_dir / "icons"
        icons_dir.mkdir(parents=True)
        logo_file = icons_dir / "college.png"
        logo_file.write_bytes(b"png-bytes")
        alt_logo = icons_dir / "env_logo.svg"
        alt_logo.write_text("<svg></svg>", encoding="utf-8")

        cfg_file = tmp_path / "branding.json"
        cfg_file.write_text(
            json.dumps(
                {
                    "product_name": "NorthTech Career Portal",
                    "logo_path": "/static/icons/college.png",
                    "primary_color": "#0f766e",
                    "footer_text": "© 2026 NorthTech Institute",
                }
            ),
            encoding="utf-8",
        )

        # File-only configuration
        loaded_file = load_branding_config(
            config_path=str(cfg_file),
            env={},
            static_dir=static_dir,
        )
        assert loaded_file["product_name"] == "NorthTech Career Portal"
        assert loaded_file["logo_path"] == "/static/icons/college.png"
        assert loaded_file["primary_color"] == "#0f766e"
        assert loaded_file["footer_text"] == "© 2026 NorthTech Institute"
        assert loaded_file["warnings"] == []

        # Environment variables override settings file
        loaded_override = load_branding_config(
            config_path=str(cfg_file),
            env={
                "BRAND_PRODUCT_NAME": "State Engineering Placement Hub",
                "BRAND_LOGO_PATH": "/static/icons/env_logo.svg",
                "BRAND_PRIMARY_COLOUR": "#1e3a8a",
                "BRAND_FOOTER_TEXT": "Powered by State Engineering T&P Cell",
            },
            static_dir=static_dir,
        )
        assert loaded_override["product_name"] == "State Engineering Placement Hub"
        assert loaded_override["logo_path"] == "/static/icons/env_logo.svg"
        assert loaded_override["primary_color"] == "#1e3a8a"
        assert loaded_override["footer_text"] == "Powered by State Engineering T&P Cell"

    def test_invalid_values_fall_back_to_defaults_with_warnings(self, tmp_path):
        bad_json = tmp_path / "broken_branding.json"
        bad_json.write_text("{not valid json", encoding="utf-8")

        cfg = load_branding_config(
            config_path=str(bad_json),
            env={
                "BRAND_PRIMARY_COLOR": "not-a-hex-color",
                "BRAND_LOGO_PATH": "../../etc/passwd.png",
            },
            static_dir=tmp_path,
        )
        assert cfg["primary_color"] == DEFAULT_PRIMARY_COLOR
        assert cfg["logo_path"] is None
        assert len(cfg["warnings"]) >= 3

        # Reject unsafe/invalid logo variants explicitly
        for bad_logo in (
            "javascript:alert(1).png",
            "http://example.com/logo.png",
            "https://example.com/logo.exe",
            "/static/icons/does-not-exist.png",
            "icons/file.png?evil=1",
        ):
            warns = []
            resolved = validate_logo_path(bad_logo, static_dir=tmp_path, warnings=warns)
            assert resolved is None
            assert len(warns) == 1

        # Allow valid HTTPS image URL
        https_warns = []
        assert (
            validate_logo_path(
                "https://cdn.college.edu/assets/crest.png",
                static_dir=tmp_path,
                warnings=https_warns,
            )
            == "https://cdn.college.edu/assets/crest.png"
        )
        assert https_warns == []

    def test_low_contrast_colors_are_adjusted_or_rejected_for_accessibility(self):
        # Bright yellow fails contrast vs white -> darkened automatically when adjust=True
        warnings_adj = []
        adjusted, was_adjusted, adj_ratio = validate_primary_color(
            "#facc15",
            adjust_low_contrast=True,
            warnings=warnings_adj,
        )
        assert was_adjusted is True
        assert adj_ratio >= MIN_CONTRAST_RATIO
        assert contrast_ratio(adjusted, "#ffffff") >= MIN_CONTRAST_RATIO
        assert len(warnings_adj) == 1

        # White cannot achieve >= 4.5:1 against white -> reaches darkest or rejected cleanly
        warnings_rej = []
        rejected, was_adjusted_rej, rej_ratio = validate_primary_color(
            "#93c5fd",
            adjust_low_contrast=False,
            warnings=warnings_rej,
        )
        assert rejected == DEFAULT_PRIMARY_COLOR
        assert was_adjusted_rej is False
        assert rej_ratio >= MIN_CONTRAST_RATIO
        assert len(warnings_rej) == 1

        # Accessible dark teal passes unchanged without warnings
        warnings_ok = []
        ok_hex, ok_adj, ok_ratio = validate_primary_color(
            "#0f766e",
            adjust_low_contrast=True,
            warnings=warnings_ok,
        )
        assert ok_hex == "#0f766e"
        assert ok_adj is False
        assert ok_ratio >= MIN_CONTRAST_RATIO
        assert warnings_ok == []


class TestBrandingTemplatesAndEmailIntegration:
    def test_email_service_renders_configured_branding(self, monkeypatch, tmp_path):
        from utils.email_service import EmailNotificationService

        static_dir = tmp_path / "static"
        icons_dir = static_dir / "icons"
        icons_dir.mkdir(parents=True)
        (icons_dir / "univ.png").write_bytes(b"img")

        cfg_file = tmp_path / "college_brand.json"
        cfg_file.write_text(
            json.dumps(
                {
                    "product_name": "Apex University Career Cell",
                    "logo_path": "/static/icons/univ.png",
                    "primary_color": "#7c2d12",
                    "footer_text": "© 2026 Apex University Training & Placement",
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setenv("BRANDING_CONFIG_PATH", str(cfg_file))
        reload_branding_config(config_path=str(cfg_file), static_dir=static_dir)

        svc = EmailNotificationService()
        assert svc.sender_name == "Apex University Career Cell"
        html = svc._format_html_layout(
            title="Drive Update",
            headline="Mock Drive Tomorrow",
            body_content="<p>Reporting time is 9:00 AM.</p>",
            cta_url="https://placements.apex.edu/tracker",
            cta_text="View Schedule",
        )
        assert "Apex University Career Cell" in html
        assert "#7c2d12" in html
        assert "/static/icons/univ.png" in html
        assert "© 2026 Apex University Training &amp; Placement" in html

    def test_web_templates_reflect_updated_name_logo_color_and_footer(
        self, client, monkeypatch, tmp_path
    ):
        static_dir = tmp_path / "static"
        icons_dir = static_dir / "icons"
        icons_dir.mkdir(parents=True)
        (icons_dir / "campus-crest.png").write_bytes(b"img")

        cfg_file = tmp_path / "brand_test.json"
        cfg_file.write_text(
            json.dumps(
                {
                    "product_name": "Metro Engineering Placement Portal",
                    "short_name": "MetroTNP",
                    "logo_path": "https://cdn.metro.edu/campus-crest.png",
                    "primary_color": "#14532d",
                    "footer_text": "© 2026 Metro Engineering College T&P",
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setenv("BRANDING_CONFIG_PATH", str(cfg_file))
        reload_branding_config()

        for route in ("/", "/login", "/privacy"):
            resp = client.get(route)
            assert resp.status_code == 200
            body = resp.data.decode("utf-8")
            assert "Metro Engineering Placement Portal" in body
            assert "https://cdn.metro.edu/campus-crest.png" in body
            assert "--primary-blue: #14532d;" in body
            assert "© 2026 Metro Engineering College T&amp;P" in body
