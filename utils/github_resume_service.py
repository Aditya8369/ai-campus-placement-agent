"""
GitHub Public Repository Evidence Service
=========================================
Inspects public GitHub repositories for an optional username without requiring
or storing any API tokens or personal data.

Capabilities:
- Normalizes GitHub usernames / URLs.
- Fetches public repositories via the GitHub REST API and handles 403/429 rate
  limits, 404 unknown profiles, and empty profiles with friendly messages.
- Detects languages, topics, and recent activity.
- Suggests up to 3 best non-fork repositories with a draft resume bullet each.
- Flags repositories missing a description or README.
"""

import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"


def normalize_github_username(raw_input: str) -> str:
    """Normalizes a GitHub username or profile URL into a clean handle."""
    if not raw_input or not isinstance(raw_input, str):
        return ""
    clean = raw_input.strip().rstrip("/")
    if not clean:
        return ""
    if "github.com/" in clean.lower():
        idx = clean.lower().rfind("github.com/")
        clean = clean[idx + len("github.com/") :].split("/")[0]
    clean = clean.lstrip("@").strip()
    clean = re.sub(r"[^a-zA-Z0-9-]", "", clean)
    return clean


def _github_get_json(
    url: str,
    timeout: float = 8.0,
    opener: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Performs an unauthenticated public GET request to the GitHub API."""
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "AI-Campus-Placement-Agent",
        },
        method="GET",
    )
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            raw = resp.read().decode("utf-8")
            return {"ok": True, "status": status, "data": json.loads(raw) if raw else None}
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 429):
            return {"ok": False, "status": exc.code, "rate_limited": True}
        if exc.code == 404:
            return {"ok": False, "status": 404, "not_found": True}
        return {"ok": False, "status": exc.code, "error": f"GitHub API returned HTTP {exc.code}."}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return {"ok": False, "status": 0, "error": "Unable to reach GitHub right now."}


def _check_repo_has_readme(
    username: str,
    repo: Dict[str, Any],
    timeout: float = 5.0,
    opener: Optional[Callable[..., Any]] = None,
) -> bool:
    """
    Checks whether a repository has a README.
    Uses inline `has_readme` if supplied (e.g. in tests), otherwise probes
    GitHub's public `/repos/{owner}/{repo}/readme` endpoint.
    """
    if "has_readme" in repo:
        return bool(repo["has_readme"])
    repo_name = str(repo.get("name") or "").strip()
    if not repo_name:
        return False
    url = f"{GITHUB_API_BASE}/repos/{urllib.parse.quote(username)}/{urllib.parse.quote(repo_name)}/readme"
    res = _github_get_json(url, timeout=timeout, opener=opener)
    return bool(res.get("ok"))


def _build_draft_bullet(repo: Dict[str, Any]) -> str:
    """Generates a factual draft resume bullet from repository metadata without inventing metrics."""
    name = str(repo.get("name") or "Project").replace("-", " ").replace("_", " ").strip()
    lang = str(repo.get("language") or "").strip()
    topics = [str(t).strip() for t in (repo.get("topics") or []) if str(t).strip()][:3]
    desc = str(repo.get("description") or "").strip().rstrip(".")

    tech_parts = []
    if lang:
        tech_parts.append(lang)
    for t in topics:
        if t.lower() != lang.lower():
            tech_parts.append(t)

    tech_str = ", ".join(tech_parts[:3])
    if desc and tech_str:
        return f"Built {name} using {tech_str} to {desc[0].lower() + desc[1:] if len(desc) > 1 else desc}."
    if desc:
        return f"Developed {name}: {desc}."
    if tech_str:
        return f"Engineered {name} using {tech_str} (add a measurable outcome or user impact)."
    return f"Developed {name} (add technologies used and measurable outcome)."


def _parse_iso_dt(value: Optional[str]) -> Optional[datetime]:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def analyze_github_for_resume(
    raw_username: str,
    max_repos: int = 20,
    check_readme: bool = True,
    opener: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Analyzes public GitHub repositories for resume enrichment.
    Stores or logs zero tokens and zero personal profile fields.
    """
    username = normalize_github_username(raw_username)
    if not username:
        return {
            "success": False,
            "status": "empty_input",
            "message": "No GitHub username provided. Enter a public GitHub username or profile URL to include repository suggestions.",
            "languages": [],
            "topics": [],
            "recent_activity": {"active_repos_90d": 0, "latest_push": None},
            "featured_repositories": [],
            "flagged_repositories": [],
        }

    repos_url = (
        f"{GITHUB_API_BASE}/users/{urllib.parse.quote(username)}/repos"
        f"?sort=updated&per_page={max(1, min(max_repos, 30))}"
    )
    resp = _github_get_json(repos_url, opener=opener)

    if resp.get("rate_limited"):
        return {
            "success": False,
            "status": "rate_limited",
            "message": (
                "GitHub API rate limit reached for unauthenticated requests. "
                "Your resume analysis still works—please try checking GitHub again in a few minutes."
            ),
            "languages": [],
            "topics": [],
            "recent_activity": {"active_repos_90d": 0, "latest_push": None},
            "featured_repositories": [],
            "flagged_repositories": [],
        }

    if resp.get("not_found"):
        return {
            "success": False,
            "status": "not_found",
            "message": "That GitHub profile was not found. Please check the username spelling and make sure the profile is public.",
            "languages": [],
            "topics": [],
            "recent_activity": {"active_repos_90d": 0, "latest_push": None},
            "featured_repositories": [],
            "flagged_repositories": [],
        }

    if not resp.get("ok"):
        return {
            "success": False,
            "status": "error",
            "message": resp.get("error") or "Could not fetch public repositories from GitHub right now.",
            "languages": [],
            "topics": [],
            "recent_activity": {"active_repos_90d": 0, "latest_push": None},
            "featured_repositories": [],
            "flagged_repositories": [],
        }

    repos = resp.get("data")
    if not isinstance(repos, list) or len(repos) == 0:
        return {
            "success": True,
            "status": "empty_profile",
            "message": "This GitHub profile has no public repositories yet. Pin or publish 1–3 projects with READMEs to showcase them on your resume.",
            "languages": [],
            "topics": [],
            "recent_activity": {"active_repos_90d": 0, "latest_push": None},
            "featured_repositories": [],
            "flagged_repositories": [],
        }

    now = datetime.now(timezone.utc)
    cutoff_90d = now - timedelta(days=90)
    lang_counts: Counter = Counter()
    topic_counts: Counter = Counter()
    active_90d = 0
    latest_push_dt: Optional[datetime] = None

    own_repos: List[Dict[str, Any]] = []
    flagged_repositories: List[Dict[str, Any]] = []

    for repo in repos:
        if not isinstance(repo, dict):
            continue
        if repo.get("fork"):
            continue
        own_repos.append(repo)

        lang = str(repo.get("language") or "").strip()
        if lang:
            lang_counts[lang] += 1

        for t in repo.get("topics") or []:
            t_str = str(t).strip()
            if t_str:
                topic_counts[t_str] += 1

        pushed_dt = _parse_iso_dt(repo.get("pushed_at"))
        if pushed_dt:
            if latest_push_dt is None or pushed_dt > latest_push_dt:
                latest_push_dt = pushed_dt
            if pushed_dt >= cutoff_90d:
                active_90d += 1

        missing_reasons: List[str] = []
        if not str(repo.get("description") or "").strip():
            missing_reasons.append("Missing description")
        has_readme = _check_repo_has_readme(username, repo, opener=opener) if check_readme else True
        if not has_readme:
            missing_reasons.append("Missing README")

        if missing_reasons:
            flagged_repositories.append({
                "name": str(repo.get("name") or "Unnamed"),
                "html_url": str(repo.get("html_url") or ""),
                "issues": missing_reasons,
            })

    if not own_repos:
        return {
            "success": True,
            "status": "only_forks",
            "message": "Only forked repositories were found on this public profile. Original repositories are strongest on a resume.",
            "languages": [],
            "topics": [],
            "recent_activity": {"active_repos_90d": 0, "latest_push": None},
            "featured_repositories": [],
            "flagged_repositories": [],
        }

    def _score_repo(r: Dict[str, Any]) -> float:
        stars = int(r.get("stargazers_count") or 0)
        forks = int(r.get("forks_count") or 0)
        has_desc = 10 if str(r.get("description") or "").strip() else 0
        has_topics = 5 if (r.get("topics") or []) else 0
        pushed_dt = _parse_iso_dt(r.get("pushed_at"))
        recency_bonus = 15 if (pushed_dt and pushed_dt >= cutoff_90d) else 0
        return stars * 3 + forks * 2 + has_desc + has_topics + recency_bonus

    ranked = sorted(own_repos, key=_score_repo, reverse=True)[:3]
    featured_repositories = [
        {
            "name": str(r.get("name") or ""),
            "html_url": str(r.get("html_url") or ""),
            "language": str(r.get("language") or "Not specified"),
            "topics": list(r.get("topics") or []),
            "stars": int(r.get("stargazers_count") or 0),
            "pushed_at": r.get("pushed_at"),
            "draft_bullet": _build_draft_bullet(r),
        }
        for r in ranked
    ]

    return {
        "success": True,
        "status": "ok",
        "message": f"Analyzed {len(own_repos)} public repositories and selected the top {len(featured_repositories)} to feature.",
        "public_repos_count": len(own_repos),
        "languages": [lang for lang, _ in lang_counts.most_common(8)],
        "topics": [topic for topic, _ in topic_counts.most_common(10)],
        "recent_activity": {
            "active_repos_90d": active_90d,
            "latest_push": latest_push_dt.strftime("%Y-%m-%d") if latest_push_dt else None,
        },
        "featured_repositories": featured_repositories,
        "flagged_repositories": flagged_repositories,
    }
