"""
Tests for Opt-In Public Student Portfolio Page (#988).

Covers:
1. Random slug creation, draft preview before publishing, and instant unpublish (404).
2. Field selection & contact-detail privacy (unselected fields and unshared contacts omitted).
3. Search engine non-indexability (`noindex`) by default vs opt-in indexing.
4. HTML escaping of all user-controlled content, URL sanitization, and abuse report link.
"""

import pytest

import config
from utils.database import init_db
from utils.public_portfolio_service import (
    PublicPortfolioService,
    ensure_portfolio_tables,
)


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    db_path = tmp_path / "public_portfolio_test.db"
    monkeypatch.setattr(config, "DATABASE_PATH", str(db_path))
    init_db()
    ensure_portfolio_tables()
    return db_path


def test_field_selection_and_contact_privacy(isolated_db):
    """Only selected fields appear in public view; contact details stay hidden unless enabled."""
    owner_data = PublicPortfolioService.save_portfolio_settings(
        "alice",
        {
            "display_name": "Alice Verma",
            "headline": "Backend & Distributed Systems Student",
            "skills": ["Python", "Flask", "PostgreSQL"],
            "projects": [
                {
                    "title": "Hidden Secret Project",
                    "description": "Should not appear when show_projects=False",
                    "url": "https://github.com/alice/secret",
                }
            ],
            "achievements": ["ICPC Regionalist", "Dean's List 2025"],
            "contact_email": "alice-private@example.edu",
            "contact_links": ["https://github.com/alice"],
            "show_name": True,
            "show_headline": False,
            "show_skills": True,
            "show_projects": False,
            "show_achievements": True,
            "show_contact": False,
        },
        publish=True,
    )

    public_view = PublicPortfolioService.get_published_portfolio_by_slug(owner_data["slug"])
    assert public_view is not None
    assert public_view["name"] == "Alice Verma"
    assert public_view["headline"] is None
    assert public_view["skills"] == ["Python", "Flask", "PostgreSQL"]
    assert public_view["projects"] == []
    assert public_view["achievements"] == ["ICPC Regionalist", "Dean's List 2025"]
    assert public_view["contact_email"] is None
    assert public_view["contact_links"] == []
    assert public_view["visible_sections"]["projects"] is False
    assert public_view["visible_sections"]["headline"] is False
    assert public_view["visible_sections"]["contact"] is False


def test_unpublish_and_slug_rotation_invalidate_public_link_immediately(isolated_db):
    """Unpublishing or rotating the slug causes the previous public lookup to return None immediately."""
    draft = PublicPortfolioService.get_owner_portfolio("alice")
    slug = draft["slug"]
    assert len(slug) >= 12
    assert draft["is_published"] is False
    assert draft["allow_indexing"] is False

    # Unpublished draft is not publicly visible
    assert PublicPortfolioService.get_published_portfolio_by_slug(slug) is None

    # Publish
    published = PublicPortfolioService.publish_portfolio(
        "alice",
        {"display_name": "Alice Verma", "skills": ["Python"], "show_name": True, "show_skills": True},
    )
    assert published["is_published"] is True
    assert PublicPortfolioService.get_published_portfolio_by_slug(slug) is not None

    # Unpublish immediately revokes public visibility
    unpublished = PublicPortfolioService.unpublish_portfolio("alice")
    assert unpublished["is_published"] is False
    assert PublicPortfolioService.get_published_portfolio_by_slug(slug) is None

    # Re-publish then regenerate slug invalidates old slug
    PublicPortfolioService.publish_portfolio("alice")
    rotated = PublicPortfolioService.regenerate_slug("alice")
    new_slug = rotated["slug"]
    assert new_slug != slug
    assert PublicPortfolioService.get_published_portfolio_by_slug(slug) is None
    assert PublicPortfolioService.get_published_portfolio_by_slug(new_slug) is not None


def test_xss_escaping_and_unsafe_url_filtering(isolated_db):
    """Unsafe javascript URLs are stripped and report submission requires a published portfolio."""
    saved = PublicPortfolioService.publish_portfolio(
        "alice",
        {
            "display_name": "Alice <script>alert(1)</script>",
            "projects": [
                {
                    "title": "Project X",
                    "url": "javascript:alert(1)",
                    "description": "<img src=x onerror=alert(2)>",
                },
                {
                    "title": "Project Y",
                    "url": "https://github.com/alice/y",
                },
            ],
            "show_projects": True,
        },
    )
    view = PublicPortfolioService.get_published_portfolio_by_slug(saved["slug"])
    assert view["projects"][0]["url"] == ""
    assert view["projects"][1]["url"] == "https://github.com/alice/y"

    rpt = PublicPortfolioService.submit_report(saved["slug"], "spam", "Details")
    assert rpt["slug"] == saved["slug"]

    PublicPortfolioService.unpublish_portfolio("alice")
    with pytest.raises(LookupError):
        PublicPortfolioService.submit_report(saved["slug"], "spam", "After unpublish")


def test_http_routes_selection_noindex_unpublish_preview_and_escaping(isolated_db):
    """End-to-end Flask tests for preview, publishing, field selection, noindex, unpublish 404, report, and XSS escaping."""
    from app import app

    app.config["TESTING"] = True
    app.config["ENFORCE_LOGIN_IN_TESTS"] = True
    app.config["WTF_CSRF_ENABLED"] = False

    with app.test_client() as owner_client, app.test_client() as visitor_client:
        with owner_client.session_transaction() as sess:
            sess["user_id"] = "student-alice"

        # 1. Configure draft with XSS payloads and hidden secret project/contact
        save_resp = owner_client.post(
            "/api/portfolio/settings",
            json={
                "display_name": "Alice <script>alert('name')</script>",
                "headline": "Systems Engineer",
                "skills": ["Python <script>alert('s')</script>", "SQL"],
                "projects": [
                    {
                        "title": "Hidden Project Title",
                        "description": "Should not render when unchecked",
                        "url": "https://example.com/hidden",
                    }
                ],
                "achievements": ["Hackathon Winner <b>2025</b>"],
                "contact_email": "do-not-leak@example.edu",
                "show_name": True,
                "show_headline": True,
                "show_skills": True,
                "show_projects": False,
                "show_achievements": True,
                "show_contact": False,
                "allow_indexing": False,
            },
        )
        assert save_resp.status_code == 200
        slug = save_resp.get_json()["portfolio"]["slug"]

        # 2. Preview works before publishing, escapes XSS, hides unselected fields/contacts
        preview_resp = owner_client.get("/portfolio/preview")
        assert preview_resp.status_code == 200
        preview_html = preview_resp.get_data(as_text=True)
        assert "Preview Mode" in preview_html
        assert "&lt;script&gt;alert(&#39;name&#39;)&lt;/script&gt;" in preview_html or "&lt;script&gt;" in preview_html
        assert "<script>alert('name')</script>" not in preview_html
        assert "Hidden Project Title" not in preview_html
        assert "do-not-leak@example.edu" not in preview_html

        # 3. Unauthenticated visitor gets 404 while unpublished
        unpub_visit = visitor_client.get(f"/u/{slug}")
        assert unpub_visit.status_code == 404
        assert "noindex" in unpub_visit.headers.get("X-Robots-Tag", "").lower()

        # 4. Publish and verify anonymous recruiter access + noindex by default + escaping + report link
        pub_resp = owner_client.post("/api/portfolio/publish", json={})
        assert pub_resp.status_code == 200

        visit_resp = visitor_client.get(f"/u/{slug}")
        assert visit_resp.status_code == 200
        assert "noindex" in visit_resp.headers.get("X-Robots-Tag", "").lower()
        html = visit_resp.get_data(as_text=True)
        assert '<meta name="robots" content="noindex' in html
        assert "<script>alert('name')</script>" not in html
        assert "<script>alert('s')</script>" not in html
        assert "&lt;script&gt;" in html
        assert "Hidden Project Title" not in html
        assert "do-not-leak@example.edu" not in html
        assert f"/u/{slug}/report" in html

        # 5. Visitor can submit a report on the published page
        report_resp = visitor_client.post(
            f"/u/{slug}/report",
            json={"reason": "inappropriate", "details": "Suspicious claim"},
        )
        assert report_resp.status_code == 201

        # 6. Opting into indexing removes noindex
        opt_in_resp = owner_client.post("/api/portfolio/settings", json={"allow_indexing": True})
        assert opt_in_resp.status_code == 200
        indexed_resp = visitor_client.get(f"/u/{slug}")
        assert indexed_resp.status_code == 200
        assert "noindex" not in indexed_resp.headers.get("X-Robots-Tag", "").lower()
        assert '<meta name="robots" content="index, follow">' in indexed_resp.get_data(as_text=True)

        # 7. Unpublish makes public URL return 404 immediately
        unpub_resp = owner_client.post("/api/portfolio/unpublish")
        assert unpub_resp.status_code == 200
        after_unpub = visitor_client.get(f"/u/{slug}")
        assert after_unpub.status_code == 404
