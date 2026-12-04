"""
Opt-In Public Student Portfolio Service (#988).

Allows students to configure and preview a selective public portfolio page backed by
a random unguessable slug, choose exactly which sections appear (name, headline,
skills, projects, achievements, optional contact info), control search-engine
indexability (noindex by default), publish or unpublish instantaneously, and accept
visitor abuse reports.
"""

from __future__ import annotations

import json
import secrets
import urllib.parse
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Union

from utils.database import get_db_connection

_MAX_SKILLS = 30
_MAX_PROJECTS = 15
_MAX_ACHIEVEMENTS = 20
_MAX_LINKS = 5
_VALID_REPORT_REASONS = {
    "spam",
    "inappropriate",
    "impersonation",
    "harassment",
    "misleading",
    "other",
}


def ensure_portfolio_tables() -> None:
    """Ensures `public_portfolios` and `public_portfolio_reports` exist in the active DB."""
    conn = get_db_connection()
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS public_portfolios (
                    id TEXT PRIMARY KEY,
                    student_id TEXT NOT NULL UNIQUE,
                    slug TEXT NOT NULL UNIQUE,
                    is_published INTEGER NOT NULL DEFAULT 0,
                    allow_indexing INTEGER NOT NULL DEFAULT 0,
                    show_name INTEGER NOT NULL DEFAULT 1,
                    show_headline INTEGER NOT NULL DEFAULT 1,
                    show_skills INTEGER NOT NULL DEFAULT 1,
                    show_projects INTEGER NOT NULL DEFAULT 1,
                    show_achievements INTEGER NOT NULL DEFAULT 1,
                    show_contact INTEGER NOT NULL DEFAULT 0,
                    display_name TEXT NOT NULL DEFAULT '',
                    headline TEXT NOT NULL DEFAULT '',
                    skills_json TEXT NOT NULL DEFAULT '[]',
                    projects_json TEXT NOT NULL DEFAULT '[]',
                    achievements_json TEXT NOT NULL DEFAULT '[]',
                    contact_email TEXT NOT NULL DEFAULT '',
                    contact_links_json TEXT NOT NULL DEFAULT '[]',
                    published_at TIMESTAMP,
                    unpublished_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_public_portfolios_slug ON public_portfolios (slug)"
            )
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_public_portfolios_student ON public_portfolios (student_id)"
            )
            conn.execute("""
                CREATE TABLE IF NOT EXISTS public_portfolio_reports (
                    id TEXT PRIMARY KEY,
                    portfolio_id TEXT NOT NULL,
                    slug TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT 'inappropriate',
                    details TEXT NOT NULL DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_portfolio_reports_pid ON public_portfolio_reports (portfolio_id, created_at DESC)"
            )
    finally:
        conn.close()


def generate_random_slug() -> str:
    """Generates a cryptographically random URL-safe slug for a public portfolio."""
    return secrets.token_urlsafe(12)


def _as_bool(val: Any, default: bool = False) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    if isinstance(val, str):
        return val.strip().lower() in ("1", "true", "yes", "on")
    return bool(val)


def _sanitize_http_url(raw_url: Any) -> str:
    url = str(raw_url or "").strip()
    if not url:
        return ""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() in ("http", "https") and parsed.netloc:
        return url[:400]
    return ""


def _parse_string_list(raw: Union[None, str, Iterable[Any]], max_items: int, max_len: int = 160) -> List[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        parts = [line.strip() for line in raw.replace("\r", "\n").split("\n")]
        if len(parts) == 1 and "," in parts[0]:
            parts = [p.strip() for p in parts[0].split(",")]
    elif isinstance(raw, Iterable):
        parts = [str(item).strip() for item in raw if item is not None]
    else:
        return []

    seen = set()
    cleaned: List[str] = []
    for item in parts:
        text = " ".join(item.split())[:max_len]
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(text)
        if len(cleaned) >= max_items:
            break
    return cleaned


def _parse_projects(raw: Any) -> List[Dict[str, str]]:
    if raw is None:
        return []
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return []
        try:
            decoded = json.loads(stripped)
            raw = decoded
        except Exception:
            lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
            raw = [{"title": ln} for ln in lines]

    if not isinstance(raw, list):
        return []

    projects: List[Dict[str, str]] = []
    for item in raw:
        if isinstance(item, str):
            title = " ".join(item.strip().split())[:140]
            if title:
                projects.append({"title": title, "description": "", "tech": "", "url": ""})
        elif isinstance(item, dict):
            title = " ".join(str(item.get("title") or "").strip().split())[:140]
            if not title:
                continue
            description = str(item.get("description") or "").strip()[:600]
            tech = " ".join(str(item.get("tech") or item.get("stack") or "").strip().split())[:160]
            url = _sanitize_http_url(item.get("url") or item.get("link"))
            projects.append(
                {
                    "title": title,
                    "description": description,
                    "tech": tech,
                    "url": url,
                }
            )
        if len(projects) >= _MAX_PROJECTS:
            break
    return projects


def _parse_contact_links(raw: Union[None, str, Iterable[Any]]) -> List[str]:
    candidates = _parse_string_list(raw, max_items=_MAX_LINKS, max_len=400)
    return [url for url in (_sanitize_http_url(c) for c in candidates) if url]


def _row_to_owner_dict(row: Any) -> Dict[str, Any]:
    def _load_json_list(raw_val: Optional[str]) -> List[Any]:
        try:
            parsed = json.loads(raw_val or "[]")
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []

    return {
        "id": row["id"],
        "student_id": row["student_id"],
        "slug": row["slug"],
        "public_path": f"/u/{row['slug']}",
        "is_published": bool(row["is_published"]),
        "allow_indexing": bool(row["allow_indexing"]),
        "show_name": bool(row["show_name"]),
        "show_headline": bool(row["show_headline"]),
        "show_skills": bool(row["show_skills"]),
        "show_projects": bool(row["show_projects"]),
        "show_achievements": bool(row["show_achievements"]),
        "show_contact": bool(row["show_contact"]),
        "display_name": row["display_name"] or "",
        "headline": row["headline"] or "",
        "skills": _load_json_list(row["skills_json"]),
        "projects": _load_json_list(row["projects_json"]),
        "achievements": _load_json_list(row["achievements_json"]),
        "contact_email": row["contact_email"] or "",
        "contact_links": _load_json_list(row["contact_links_json"]),
        "published_at": str(row["published_at"]) if row["published_at"] else None,
        "unpublished_at": str(row["unpublished_at"]) if row["unpublished_at"] else None,
        "created_at": str(row["created_at"]) if row["created_at"] else None,
        "updated_at": str(row["updated_at"]) if row["updated_at"] else None,
    }


def build_public_view(portfolio: Dict[str, Any]) -> Dict[str, Any]:
    """
    Strictly projects ONLY the fields the student selected for public display.
    Unchecked sections and unshared contact details are completely omitted.
    """
    show_contact = bool(portfolio.get("show_contact"))
    raw_email = (portfolio.get("contact_email") or "").strip() if show_contact else ""
    raw_links = list(portfolio.get("contact_links") or []) if show_contact else []

    public_badges: List[Dict[str, Any]] = []
    student_id = (portfolio.get("student_id") or "").strip()
    if student_id:
        try:
            from utils.achievement_badge_service import get_public_student_badges
            public_badges = get_public_student_badges(student_id)
        except Exception:
            public_badges = []

    return {
        "slug": portfolio["slug"],
        "is_published": bool(portfolio.get("is_published")),
        "allow_indexing": bool(portfolio.get("allow_indexing")),
        "name": (portfolio.get("display_name") or "").strip() if portfolio.get("show_name") else None,
        "headline": (portfolio.get("headline") or "").strip() if portfolio.get("show_headline") else None,
        "skills": list(portfolio.get("skills") or []) if portfolio.get("show_skills") else [],
        "projects": list(portfolio.get("projects") or []) if portfolio.get("show_projects") else [],
        "achievements": list(portfolio.get("achievements") or []) if portfolio.get("show_achievements") else [],
        "public_badges": public_badges,
        "contact_email": raw_email or None,
        "contact_links": raw_links,
        "visible_sections": {
            "name": bool(portfolio.get("show_name")) and bool((portfolio.get("display_name") or "").strip()),
            "headline": bool(portfolio.get("show_headline")) and bool((portfolio.get("headline") or "").strip()),
            "skills": bool(portfolio.get("show_skills")) and bool(portfolio.get("skills")),
            "projects": bool(portfolio.get("show_projects")) and bool(portfolio.get("projects")),
            "achievements": bool(portfolio.get("show_achievements")) and bool(portfolio.get("achievements")),
            "contact": show_contact and bool(raw_email or raw_links),
        },
        "report_url": f"/u/{portfolio['slug']}/report",
    }


class PublicPortfolioService:
    """Service managing opt-in public portfolio drafts, previews, publishing, and reports."""

    @classmethod
    def _ensure_owner_row(cls, cursor: Any, student_id: str) -> Dict[str, Any]:
        cursor.execute("SELECT * FROM public_portfolios WHERE student_id = ?", (student_id,))
        row = cursor.fetchone()
        if row:
            return _row_to_owner_dict(row)

        portfolio_id = f"pf-{uuid.uuid4().hex[:12]}"
        slug = generate_random_slug()
        now_iso = datetime.now(timezone.utc).isoformat()
        cursor.execute(
            """
            INSERT INTO public_portfolios
            (id, student_id, slug, is_published, allow_indexing,
             show_name, show_headline, show_skills, show_projects, show_achievements, show_contact,
             display_name, headline, skills_json, projects_json, achievements_json,
             contact_email, contact_links_json, created_at, updated_at)
            VALUES (?, ?, ?, 0, 0, 1, 1, 1, 1, 1, 0, '', '', '[]', '[]', '[]', '', '[]', ?, ?)
            """,
            (portfolio_id, student_id, slug, now_iso, now_iso),
        )
        cursor.execute("SELECT * FROM public_portfolios WHERE id = ?", (portfolio_id,))
        return _row_to_owner_dict(cursor.fetchone())

    @classmethod
    def get_owner_portfolio(cls, student_id: str) -> Dict[str, Any]:
        """Loads or initializes the student's private portfolio configuration + live preview."""
        ensure_portfolio_tables()
        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.cursor()
                owner_data = cls._ensure_owner_row(cursor, student_id)
        finally:
            conn.close()

        owner_data["preview"] = build_public_view(owner_data)
        return owner_data

    @classmethod
    def save_portfolio_settings(
        cls,
        student_id: str,
        payload: Dict[str, Any],
        *,
        publish: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Updates selected fields, visibility toggles, and optional publish/indexing preferences."""
        ensure_portfolio_tables()
        now_iso = datetime.now(timezone.utc).isoformat()

        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.cursor()
                current = cls._ensure_owner_row(cursor, student_id)

                display_name = (
                    " ".join(str(payload["display_name"]).strip().split())[:120]
                    if "display_name" in payload and payload["display_name"] is not None
                    else current["display_name"]
                )
                headline = (
                    " ".join(str(payload["headline"]).strip().split())[:220]
                    if "headline" in payload and payload["headline"] is not None
                    else current["headline"]
                )
                skills = (
                    _parse_string_list(payload["skills"], max_items=_MAX_SKILLS, max_len=80)
                    if "skills" in payload
                    else current["skills"]
                )
                projects = (
                    _parse_projects(payload["projects"])
                    if "projects" in payload
                    else current["projects"]
                )
                achievements = (
                    _parse_string_list(payload["achievements"], max_items=_MAX_ACHIEVEMENTS, max_len=240)
                    if "achievements" in payload
                    else current["achievements"]
                )
                contact_email = (
                    str(payload["contact_email"] or "").strip()[:160]
                    if "contact_email" in payload
                    else current["contact_email"]
                )
                contact_links = (
                    _parse_contact_links(payload["contact_links"])
                    if "contact_links" in payload
                    else current["contact_links"]
                )

                show_name = _as_bool(payload.get("show_name"), current["show_name"])
                show_headline = _as_bool(payload.get("show_headline"), current["show_headline"])
                show_skills = _as_bool(payload.get("show_skills"), current["show_skills"])
                show_projects = _as_bool(payload.get("show_projects"), current["show_projects"])
                show_achievements = _as_bool(payload.get("show_achievements"), current["show_achievements"])
                show_contact = _as_bool(payload.get("show_contact"), current["show_contact"])
                allow_indexing = _as_bool(payload.get("allow_indexing"), current["allow_indexing"])

                is_published = (
                    bool(publish)
                    if publish is not None
                    else _as_bool(payload.get("is_published"), current["is_published"])
                )

                published_at = current["published_at"]
                unpublished_at = current["unpublished_at"]
                if is_published and not current["is_published"]:
                    published_at = now_iso
                elif not is_published and current["is_published"]:
                    unpublished_at = now_iso

                cursor.execute(
                    """
                    UPDATE public_portfolios
                    SET is_published = ?,
                        allow_indexing = ?,
                        show_name = ?,
                        show_headline = ?,
                        show_skills = ?,
                        show_projects = ?,
                        show_achievements = ?,
                        show_contact = ?,
                        display_name = ?,
                        headline = ?,
                        skills_json = ?,
                        projects_json = ?,
                        achievements_json = ?,
                        contact_email = ?,
                        contact_links_json = ?,
                        published_at = ?,
                        unpublished_at = ?,
                        updated_at = ?
                    WHERE student_id = ?
                    """,
                    (
                        1 if is_published else 0,
                        1 if allow_indexing else 0,
                        1 if show_name else 0,
                        1 if show_headline else 0,
                        1 if show_skills else 0,
                        1 if show_projects else 0,
                        1 if show_achievements else 0,
                        1 if show_contact else 0,
                        display_name,
                        headline,
                        json.dumps(skills),
                        json.dumps(projects),
                        json.dumps(achievements),
                        contact_email,
                        json.dumps(contact_links),
                        published_at,
                        unpublished_at,
                        now_iso,
                        student_id,
                    ),
                )
                cursor.execute("SELECT * FROM public_portfolios WHERE student_id = ?", (student_id,))
                updated = _row_to_owner_dict(cursor.fetchone())
        finally:
            conn.close()

        updated["preview"] = build_public_view(updated)
        return updated

    @classmethod
    def publish_portfolio(cls, student_id: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Publishes the student's portfolio immediately using optional updated field selections."""
        return cls.save_portfolio_settings(student_id, payload or {}, publish=True)

    @classmethod
    def unpublish_portfolio(cls, student_id: str) -> Dict[str, Any]:
        """Immediately takes the student's public portfolio offline (public slug returns 404)."""
        return cls.save_portfolio_settings(student_id, {}, publish=False)

    @classmethod
    def regenerate_slug(cls, student_id: str) -> Dict[str, Any]:
        """Rotates the random public slug so old links stop working immediately."""
        ensure_portfolio_tables()
        now_iso = datetime.now(timezone.utc).isoformat()
        new_slug = generate_random_slug()
        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.cursor()
                cls._ensure_owner_row(cursor, student_id)
                cursor.execute(
                    """
                    UPDATE public_portfolios
                    SET slug = ?, updated_at = ?
                    WHERE student_id = ?
                    """,
                    (new_slug, now_iso, student_id),
                )
                cursor.execute("SELECT * FROM public_portfolios WHERE student_id = ?", (student_id,))
                updated = _row_to_owner_dict(cursor.fetchone())
        finally:
            conn.close()

        updated["preview"] = build_public_view(updated)
        return updated

    @classmethod
    def get_published_portfolio_by_slug(cls, slug: str) -> Optional[Dict[str, Any]]:
        """
        Fetches a published portfolio by random slug, or None if missing or unpublished.
        Unpublished portfolios always return None so routes immediately respond 404.
        """
        clean_slug = (slug or "").strip()
        if not clean_slug:
            return None
        ensure_portfolio_tables()
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM public_portfolios WHERE slug = ? AND is_published = 1",
                (clean_slug,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return build_public_view(_row_to_owner_dict(row))
        finally:
            conn.close()

    @classmethod
    def submit_report(cls, slug: str, reason: str, details: str = "") -> Dict[str, Any]:
        """Records an abuse/concern report against a published public portfolio page."""
        clean_slug = (slug or "").strip()
        if not clean_slug:
            raise LookupError("Portfolio not found.")

        clean_reason = (reason or "inappropriate").strip().lower()
        if clean_reason not in _VALID_REPORT_REASONS:
            clean_reason = "other"
        clean_details = (details or "").strip()[:500]
        now_iso = datetime.now(timezone.utc).isoformat()

        ensure_portfolio_tables()
        conn = get_db_connection()
        try:
            with conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT id FROM public_portfolios WHERE slug = ? AND is_published = 1",
                    (clean_slug,),
                )
                row = cursor.fetchone()
                if not row:
                    raise LookupError("Portfolio not found or unavailable.")
                report_id = f"rpt-{uuid.uuid4().hex[:12]}"
                cursor.execute(
                    """
                    INSERT INTO public_portfolio_reports (id, portfolio_id, slug, reason, details, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (report_id, row["id"], clean_slug, clean_reason, clean_details, now_iso),
                )
                return {
                    "id": report_id,
                    "slug": clean_slug,
                    "reason": clean_reason,
                    "created_at": now_iso,
                }
        finally:
            conn.close()
