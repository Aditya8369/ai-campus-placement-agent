import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

KNOWN_TECH_KEYWORDS = frozenset(
    {
        "python",
        "java",
        "c++",
        "c#",
        "javascript",
        "typescript",
        "go",
        "rust",
        "kotlin",
        "swift",
        "sql",
        "mysql",
        "postgresql",
        "mongodb",
        "redis",
        "sqlite",
        "react",
        "next.js",
        "nextjs",
        "angular",
        "vue",
        "node.js",
        "nodejs",
        "express",
        "flask",
        "fastapi",
        "django",
        "spring",
        "spring boot",
        "tailwind",
        "html",
        "css",
        "docker",
        "kubernetes",
        "aws",
        "gcp",
        "azure",
        "git",
        "github actions",
        "linux",
        "tensorflow",
        "pytorch",
        "scikit-learn",
        "pandas",
        "numpy",
        "graphql",
        "rest",
        "grpc",
    }
)

# Date format families
DATE_PATTERNS: Dict[str, re.Pattern] = {
    "Month_YYYY": re.compile(
        r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+20\d{2}\b",
        re.IGNORECASE,
    ),
    "MM_YYYY": re.compile(r"\b(?:0?[1-9]|1[0-2])/(?:20\d{2}|\d{2})\b"),
    "YYYY_MM": re.compile(r"\b20\d{2}-(?:0[1-9]|1[0-2])\b"),
}

URL_CANDIDATE_RE = re.compile(
    r"(?:https?://[^\s<>\"')\]]+|(?:www\.|github\.com/|linkedin\.com/in/)[^\s<>\"')\]]+|http://localhost[^\s]*)",
    re.IGNORECASE,
)

MALFORMED_URL_RE = re.compile(
    r"\b(?:htp://|https//|http//|www\.[a-z0-9-]+\s+[a-z]+)\S*",
    re.IGNORECASE,
)


class PortfolioAuditError(Exception):
    """Raised when portfolio audit input validation fails."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def check_link_syntax_validity(combined_text: str) -> Dict[str, Any]:
    """
    Validates URL syntax across resume text and project descriptions:
      - Flags malformed schemes (e.g., `htp://`, `https//`), localhost links,
        missing TLDs, or URLs with trailing punctuation/broken spaces.
      - Checks whether at least one valid GitHub or portfolio link is present.
    """
    issues: List[str] = []
    valid_urls: List[str] = []

    for bad_match in MALFORMED_URL_RE.finditer(combined_text):
        issues.append(f"Malformed URL syntax detected: '{bad_match.group(0)}'.")

    for match in URL_CANDIDATE_RE.finditer(combined_text):
        raw_url = match.group(0).rstrip(".,;:")
        normalized = raw_url if raw_url.lower().startswith(("http://", "https://")) else f"https://{raw_url}"
        parsed = urlparse(normalized)
        host = (parsed.netloc or "").lower()

        if "localhost" in host or host.startswith("127."):
            issues.append(f"Local development URL found ('{raw_url}'); replace with a public deployed or GitHub URL.")
            continue

        if "." not in host or len(host.split(".")[-1]) < 2:
            issues.append(f"Invalid domain in URL '{raw_url}'.")
            continue

        if "github.com" in host and parsed.path.strip("/") == "":
            issues.append("Generic 'github.com' link found without your username or repository path.")
            continue

        valid_urls.append(raw_url)

    has_repo_or_portfolio = any(
        any(dom in u.lower() for dom in ("github.com/", "gitlab.com/", "vercel.app", "netlify.app", "linkedin.com/in/"))
        for u in valid_urls
    )
    if not valid_urls:
        issues.append("No valid GitHub, LinkedIn, or live portfolio URL detected.")
    elif not has_repo_or_portfolio:
        issues.append("Links found, but none point to a GitHub/GitLab repository or live project deployment.")

    passed = len(issues) == 0
    return {
        "id": "link_syntax",
        "title": "Link Syntax & Portfolio URL Validity",
        "passed": passed,
        "weight": 25,
        "valid_urls": valid_urls,
        "issues": issues,
        "remediation": (
            "All detected profile and project URLs are well-formed."
            if passed
            else "Fix broken URL schemes, remove localhost links, and include full HTTPS links to your GitHub profile and live project demos."
        ),
    }


def check_date_consistency(combined_text: str) -> Dict[str, Any]:
    """
    Verifies that education, internship, and project timelines use a single
    consistent date notation style rather than mixing e.g. 'Jun 2026' and '06/2026'.
    """
    detected_styles: Dict[str, List[str]] = {}
    for style_name, pattern in DATE_PATTERNS.items():
        matches = pattern.findall(combined_text)
        if matches:
            detected_styles[style_name] = matches[:4]

    issues: List[str] = []
    if len(detected_styles) == 0:
        issues.append("No explicit month/year dates detected across experience, education, or projects.")
    elif len(detected_styles) > 1:
        summary_parts = [
            f"{style.replace('_', ' ')} ({', '.join(samples[:2])})"
            for style, samples in detected_styles.items()
        ]
        issues.append(
            "Inconsistent date formats mixed in the same document: " + " vs. ".join(summary_parts) + "."
        )

    passed = len(issues) == 0
    return {
        "id": "date_consistency",
        "title": "Consistent Timeline & Date Formatting",
        "passed": passed,
        "weight": 20,
        "detected_styles": list(detected_styles.keys()),
        "issues": issues,
        "remediation": (
            "Timeline dates follow a single consistent format."
            if passed
            else "Standardize all education, internship, and project dates to one format (recommended: 'Mon YYYY – Mon YYYY', e.g., 'Jun 2026 – Sep 2026')."
        ),
    }


def check_tech_stack_coverage(
    resume_text: str,
    project_descriptions: str,
) -> Dict[str, Any]:
    """
    Checks whether the resume and project descriptions explicitly name concrete
    programming languages, frameworks, databases, and developer tools.
    """
    combined = f"{resume_text}\n{project_descriptions}".lower()
    matched_tech: List[str] = []
    for kw in sorted(KNOWN_TECH_KEYWORDS):
        escaped = re.escape(kw)
        if re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", combined):
            matched_tech.append(kw)

    issues: List[str] = []
    if len(matched_tech) < 4:
        issues.append(
            f"Only {len(matched_tech)} recognizable tech stack keyword(s) detected; campus ATS screeners expect explicit languages, frameworks, and databases."
        )

    if project_descriptions.strip():
        project_blocks = [
            blk.strip()
            for blk in re.split(r"\n\s*\n", project_descriptions.strip())
            if blk.strip()
        ]
        for idx, block in enumerate(project_blocks, start=1):
            block_lower = block.lower()
            has_tech = any(
                re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", block_lower)
                for kw in KNOWN_TECH_KEYWORDS
            )
            if not has_tech:
                first_line = block.splitlines()[0][:55]
                issues.append(
                    f"Project #{idx} ('{first_line}') does not explicitly mention its tech stack."
                )

    passed = len(issues) == 0
    return {
        "id": "tech_stack_coverage",
        "title": "Tech-Stack Coverage & Project Attribution",
        "passed": passed,
        "weight": 25,
        "detected_technologies": matched_tech,
        "issues": issues,
        "remediation": (
            f"Strong tech-stack coverage ({len(matched_tech)} technologies explicitly identified)."
            if passed
            else "List a dedicated 'Tech Stack:' line under every project (e.g., 'Tech Stack: Python, FastAPI, PostgreSQL, Docker') so recruiters and ATS parsers map tools directly to outcomes."
        ),
    }


def check_bullet_conciseness(combined_text: str) -> Dict[str, Any]:
    """
    Audits bullet points across resume and project descriptions for scannability:
      - Flags verbose wall-of-text bullets (> 28 words)
      - Flags ultra-short fragmented bullets (< 5 words)
      - Checks that at least 2 structured bullet points exist
    """
    bullet_lines: List[str] = []
    for raw_line in combined_text.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith(("-", "•", "*")):
            clean_bullet = stripped.lstrip("-•* ").strip()
            if clean_bullet:
                bullet_lines.append(clean_bullet)

    issues: List[str] = []
    long_bullets: List[str] = []
    short_bullets: List[str] = []

    if len(bullet_lines) < 2:
        issues.append(
            f"Only {len(bullet_lines)} bullet point(s) detected; use concise '-' or '•' bullets instead of dense paragraphs."
        )

    for b in bullet_lines:
        word_count = len(b.split())
        if word_count > 28:
            long_bullets.append(f"'{b[:50]}...' ({word_count} words)")
        elif word_count < 5:
            short_bullets.append(f"'{b}' ({word_count} words)")

    if long_bullets:
        issues.append(
            f"{len(long_bullets)} bullet(s) exceed 28 words and hurt 6-second recruiter scanning: {', '.join(long_bullets[:2])}."
        )
    if short_bullets:
        issues.append(
            f"{len(short_bullets)} bullet(s) are under 5 words and lack context: {', '.join(short_bullets[:2])}."
        )

    passed = len(issues) == 0
    return {
        "id": "bullet_conciseness",
        "title": "Bullet Conciseness & Scannability (5–28 Words)",
        "passed": passed,
        "weight": 30,
        "total_bullets_checked": len(bullet_lines),
        "issues": issues,
        "remediation": (
            f"All {len(bullet_lines)} bullet points are crisp and within the ideal 5–28 word range."
            if passed
            else "Trim long bullets to 1–2 lines (12–25 words) using Action + Tech + Quantified Impact, and expand fragments under 5 words."
        ),
    }


def run_portfolio_readiness_audit(
    resume_text: str,
    project_descriptions: str = "",
) -> Dict[str, Any]:
    """
    Executes all deterministic portfolio & resume hygiene checks and returns
    a structured checklist with pass/fail badges, score, and remediation tips.
    """
    clean_resume = (resume_text or "").strip()
    clean_projects = (project_descriptions or "").strip()

    if not clean_resume and not clean_projects:
        raise PortfolioAuditError(
            "Please paste your resume text and/or project descriptions to run the readiness checklist."
        )

    combined = "\n\n".join(part for part in (clean_resume, clean_projects) if part)

    checks = [
        check_link_syntax_validity(combined),
        check_date_consistency(combined),
        check_tech_stack_coverage(clean_resume, clean_projects),
        check_bullet_conciseness(combined),
    ]

    earned_score = sum(c["weight"] for c in checks if c["passed"])
    passed_count = sum(1 for c in checks if c["passed"])
    total_checks = len(checks)

    if earned_score >= 90:
        verdict = "Submission Ready — Passes All Portfolio Hygiene Checks"
    elif earned_score >= 65:
        verdict = "Almost Ready — Fix Highlighted Hygiene Warnings Before Submitting"
    else:
        verdict = "Needs Cleanup — Address Multiple Formatting & Link Issues"

    return {
        "score": earned_score,
        "verdict": verdict,
        "passed_count": passed_count,
        "total_checks": total_checks,
        "checks": checks,
    }
