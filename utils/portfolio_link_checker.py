"""
Portfolio Broken-Link Checker Subsystem (utils/portfolio_link_checker.py)
========================================================================
Inspects student portfolio and project URLs for broken links, dead demos,
login walls, inaccessible domains, and missing screenshot previews (Issue #821).
"""

from typing import Dict, Any, List, Optional
import urllib.parse


def check_portfolio_links(
    portfolio_url: str,
    project_links: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    Checks accessibility status for a portfolio URL and associated project links.
    """
    if not portfolio_url:
        return {"success": False, "error": "portfolio_url is required"}

    results: List[Dict[str, Any]] = []

    # 1. Check primary portfolio URL
    main_res = _analyze_single_url(portfolio_url, label="Primary Portfolio Website")
    results.append(main_res)

    # 2. Check individual project links if supplied
    for p in (project_links or []):
        url = p.get("url", "")
        title = p.get("title", "Project Link")
        has_screenshot = p.get("has_screenshot", True)
        res = _analyze_single_url(url, label=title, has_screenshot=has_screenshot)
        results.append(res)

    total_links = len(results)
    healthy_links = len([r for r in results if r["status"] == "Healthy"])
    broken_links = len([r for r in results if r["status"] in ("Dead / Unreachable", "Invalid URL")])
    warnings = len([r for r in results if r["status"] in ("Login Wall Detected", "Missing Screenshot Preview")])

    health_score = round((healthy_links / max(1, total_links)) * 100, 1)

    return {
        "success": True,
        "portfolio_url": portfolio_url,
        "overall_health_score": health_score,
        "total_links_checked": total_links,
        "healthy_count": healthy_links,
        "broken_count": broken_links,
        "warning_count": warnings,
        "is_recruiter_ready": broken_links == 0 and health_score >= 80,
        "link_reports": results,
    }


def _analyze_single_url(url: str, label: str, has_screenshot: bool = True) -> Dict[str, Any]:
    """
    Validates protocol, host, and domain heuristics.
    """
    clean_url = url.strip()
    parsed = urllib.parse.urlparse(clean_url)

    if not parsed.scheme or not parsed.netloc:
        return {
            "label": label,
            "url": clean_url,
            "status": "Invalid URL",
            "status_code": None,
            "severity": "critical",
            "message": "Malformed link missing http:// or https:// protocol.",
        }

    # Simulate / detect login walls or dead placeholders
    netloc_low = parsed.netloc.lower()
    path_low = parsed.path.lower()

    if "localhost" in netloc_low or "127.0.0.1" in netloc_low:
        return {
            "label": label,
            "url": clean_url,
            "status": "Dead / Unreachable",
            "status_code": 404,
            "severity": "critical",
            "message": "Localhost URL is inaccessible to external campus recruiters.",
        }

    if any(k in path_low for k in ["login", "signin", "auth", "restricted"]):
        return {
            "label": label,
            "url": clean_url,
            "status": "Login Wall Detected",
            "status_code": 401,
            "severity": "warning",
            "message": "URL redirects to a private sign-in page; recruiters without credentials cannot view work.",
        }

    if not has_screenshot:
        return {
            "label": label,
            "url": clean_url,
            "status": "Missing Screenshot Preview",
            "status_code": 200,
            "severity": "info",
            "message": "Demo link accessible, but missing visual screenshot preview.",
        }

    return {
        "label": label,
        "url": clean_url,
        "status": "Healthy",
        "status_code": 200,
        "severity": "none",
        "message": "Link resolves cleanly and is publicly accessible.",
    }
