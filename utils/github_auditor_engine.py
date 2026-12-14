import re
from typing import Any, Dict, List, Tuple

README_AUDIT_CRITERIA: Tuple[Dict[str, Any], ...] = (
    {
        "id": "overview_header",
        "label": "Project Title & Value Proposition",
        "weight": 12,
        "heading_patterns": (r"^#\s+.+",),
        "content_patterns": (r"^#\s+\S+",),
        "remediation": "Start with a clear `# Project Name` H1 title followed by a 2–3 sentence summary of the problem solved and target users.",
    },
    {
        "id": "architecture_section",
        "label": "System Architecture & Data Flow",
        "weight": 16,
        "heading_patterns": (
            r"^#{2,3}\s+.*(?:architecture|system\s+design|data\s+flow|how\s+it\s+works|components)\b",
        ),
        "content_patterns": (
            r"\b(?:architecture|data\s+flow|request\s+lifecycle|blueprint|service\s+layer|pipeline)\b",
        ),
        "remediation": "Add an `## Architecture` section outlining client, API, engine/service, and database/storage layers.",
    },
    {
        "id": "tech_stack",
        "label": "Tech Stack & Core Dependencies",
        "weight": 10,
        "heading_patterns": (
            r"^#{2,3}\s+.*(?:tech\s+stack|built\s+with|technologies|stack)\b",
        ),
        "content_patterns": (
            r"\b(?:python|fastapi|flask|react|next\.js|node\.js|typescript|postgresql|mysql|sqlite|mongodb|docker|redis)\b",
        ),
        "remediation": "List the primary backend, frontend, database, and deployment technologies under `## Tech Stack`.",
    },
    {
        "id": "quickstart_commands",
        "label": "Local Quickstart & Run Commands",
        "weight": 20,
        "heading_patterns": (
            r"^#{2,3}\s+.*(?:quickstart|quick\s+start|getting\s+started|installation|setup|local\s+development|running\s+locally)\b",
        ),
        "content_patterns": (
            r"```(?:bash|sh|shell|powershell|console|zsh)?[\s\S]*?(?:git\s+clone|pip\s+install|npm\s+install|yarn|docker\s+compose|flask\s+run|uvicorn|python\s+)[\s\S]*?```",
        ),
        "remediation": "Add a `## Quickstart` section with fenced shell commands (`git clone`, virtual environment/dependency install, and local server startup).",
    },
    {
        "id": "env_variables",
        "label": "Environment Variables & `.env.example` Guide",
        "weight": 14,
        "heading_patterns": (
            r"^#{2,3}\s+.*(?:environment|env\s+var|configuration|secrets)\b",
        ),
        "content_patterns": (
            r"(?:\.env(?:\.example)?|[A-Z][A-Z0-9_]{2,}=)",
        ),
        "remediation": "Document required environment variables (e.g., `FLASK_APP`, `SECRET_KEY`, `DATABASE_URL`) and `.env.example` setup instructions.",
    },
    {
        "id": "api_or_usage",
        "label": "API Endpoints / Usage Examples",
        "weight": 10,
        "heading_patterns": (
            r"^#{2,3}\s+.*(?:api|endpoints|usage|features|routes|examples)\b",
        ),
        "content_patterns": (
            r"(?:\b(?:GET|POST|PUT|PATCH|DELETE)\s+/|curl\s+|http://127\.0\.0\.1|localhost:\d+)",
        ),
        "remediation": "Include concrete usage examples or key `GET`/`POST` endpoint contracts so recruiters can verify functionality immediately.",
    },
    {
        "id": "testing_commands",
        "label": "Automated Testing Instructions",
        "weight": 12,
        "heading_patterns": (
            r"^#{2,3}\s+.*(?:test|testing|verification|ci|quality)\b",
        ),
        "content_patterns": (
            r"\b(?:pytest|unittest|jest|vitest|npm\s+test|go\s+test|cargo\s+test)\b",
        ),
        "remediation": "Add a `## Testing` section showing how to run the automated test suite (e.g., `pytest -v`).",
    },
    {
        "id": "license_contributing",
        "label": "License & Contribution Hygiene",
        "weight": 6,
        "heading_patterns": (
            r"^#{2,3}\s+.*(?:license|contributing|acknowledgments)\b",
        ),
        "content_patterns": (
            r"\b(?:mit\s+license|apache\s+2\.0|gpl|bsd|contributing\.md|pull\s+request)\b",
        ),
        "remediation": "Reference your open-source license (`MIT` / `Apache-2.0`) and contribution workflow at the bottom of `README.md`.",
    },
)


class GitHubAuditorError(Exception):
    """Raised when repository audit inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def build_readme_skeleton(
    repo_name: str = "Campus-Placement-Platform",
    repo_summary: str = "A modular full-stack web application engineered for automated campus placement workflows and technical interview preparation.",
    tech_stack: str = "Python 3.11+, Flask, SQLite, Bootstrap 5, Vanilla JavaScript, Pytest",
    github_handle: str = "Aditya8369",
) -> str:
    clean_name = (repo_name or "Campus-Placement-Platform").strip()
    clean_slug = re.sub(r"[^A-Za-z0-9._-]+", "-", clean_name).strip("-") or "project-repo"
    clean_summary = (repo_summary or "").strip()
    clean_stack = (tech_stack or "Python, Flask, SQLite, JavaScript, Pytest").strip()
    clean_user = (github_handle or "your-username").strip().lstrip("@")

    stack_items = [s.strip() for s in clean_stack.split(",") if s.strip()]
    stack_bullets = "\n".join(f"- **{item}**" for item in stack_items)

    return "\n".join(
        [
            f"# {clean_name}",
            "",
            f"{clean_summary}",
            "",
            "---",
            "",
            "## Architecture",
            "",
            "```text",
            "Browser Client (Bootstrap 5 + Vanilla JS)",
            "       │  REST / JSON (CSRF-Protected)",
            "       ▼",
            "Flask Blueprints Layer (blueprints/*.py)",
            "       │  Validated Payloads",
            "       ▼",
            "Deterministic Engines & Stores (utils/*.py)",
            "       │  Parameterized SQLite / Curated JSON",
            "       ▼",
            "SQLite Persistence & Export Artifacts (.md / .csv / .json / .ics)",
            "```",
            "",
            "- **Presentation Layer:** Responsive HTML5 templates and modular ES6+ controllers with client-side DOM escaping.",
            "- **Application Layer:** Self-contained Flask Blueprints exposing REST endpoints and file-download routes.",
            "- **Domain & Data Layer:** Stateless evaluation engines paired with session-scoped SQLite tables.",
            "",
            "## Tech Stack",
            "",
            stack_bullets,
            "",
            "## Quickstart",
            "",
            "```bash",
            f"git clone [https://github.com/](https://github.com/){clean_user}/{clean_slug}.git",
            f"cd {clean_slug}",
            "",
            "python3 -m venv .venv",
            "source .venv/bin/activate  # On Windows: .venv\\Scripts\\Activate.ps1",
            "",
            "pip install --upgrade pip",
            "pip install -r requirements.txt",
            "cp .env.example .env",
            "",
            "flask run --port 5000",
            "```",
            "",
            "Open `http://127.0.0.1:5000` in your browser.",
            "",
            "## Environment Variables",
            "",
            "Copy `.env.example` to `.env` and configure the following variables:",
            "",
            "| Variable | Required | Default | Description |",
            "| :--- | :---: | :--- | :--- |",
            "| `FLASK_APP` | Yes | `app.py` | Entrypoint module for the Flask CLI |",
            "| `SECRET_KEY` | Yes | `change-me-in-prod` | Cryptographic key for signed session cookies & CSRF |",
            "| `DATABASE_PATH` | No | `instance/placement.db` | Local SQLite database file path |",
            "",
            "## API Endpoints & Usage",
            "",
            "| Method | Endpoint | Description |",
            "| :--- | :--- | :--- |",
            "| `GET` | `/` | Main dashboard workspace |",
            "| `POST` | `/api/health` | Service readiness and configuration check |",
            "",
            "## Testing",
            "",
            "Run the isolated `pytest` unit and route test suite:",
            "",
            "```bash",
            "pytest -v",
            "```",
            "",
            "## Contributing & License",
            "",
            "Contributions are welcome! Please open an issue or submit a pull request with unit tests passing.",
            "Licensed under the **MIT License**.",
            "",
        ]
    )


def audit_github_readme(
    readme_text: str,
    repo_name: str = "",
    repo_summary: str = "",
    tech_stack: str = "",
    github_handle: str = "",
) -> Dict[str, Any]:
    """
    Deterministically scores a pasted `README.md` across 8 recruiter & open-source
    readiness criteria (overview, architecture, tech stack, quickstart commands,
    environment variables, API/usage, testing instructions, and license/contributing),
    and generates a copy-ready `README.md` skeleton.
    """
    raw = (readme_text or "").strip()
    if len(raw) < 20:
        raise GitHubAuditorError(
            "Please paste at least 20 characters of `README.md` content to run a repository audit."
        )
    if len(raw) > 40000:
        raise GitHubAuditorError("README content exceeds maximum allowed length of 40,000 characters.")

    lines = raw.splitlines()
    inferred_title = ""
    for ln in lines:
        m = re.match(r"^#\s+(.+)$", ln.strip())
        if m:
            inferred_title = m.group(1).strip()
            break

    effective_repo_name = (repo_name or inferred_title or "Campus-Placement-Platform").strip()
    effective_summary = (
        repo_summary
        or "A modular full-stack web application engineered for automated campus placement workflows and technical interview preparation."
    ).strip()
    effective_stack = (
        tech_stack or "Python 3.11+, Flask, SQLite, Bootstrap 5, Vanilla JavaScript, Pytest"
    ).strip()
    effective_handle = (github_handle or "Aditya8369").strip()

    earned_points = 0
    total_points = sum(int(c["weight"]) for c in README_AUDIT_CRITERIA)
    checklist_results: List[Dict[str, Any]] = []
    missing_items: List[Dict[str, Any]] = []

    for crit in README_AUDIT_CRITERIA:
        weight = int(crit["weight"])
        has_heading = any(
            re.search(pat, raw, flags=re.IGNORECASE | re.MULTILINE)
            for pat in crit["heading_patterns"]
        )
        has_content = any(
            re.search(pat, raw, flags=re.IGNORECASE | re.MULTILINE)
            for pat in crit["content_patterns"]
        )

        # Require either explicit section heading or concrete evidence pattern
        passed = has_heading or has_content
        if crit["id"] in ("quickstart_commands", "env_variables", "testing_commands"):
            # For operational sections, require concrete command/env pattern
            passed = has_content

        pts = weight if passed else 0
        earned_points += pts

        entry = {
            "id": crit["id"],
            "label": crit["label"],
            "weight": weight,
            "earned_points": pts,
            "passed": passed,
            "status": "Present" if passed else "Missing",
            "remediation": "" if passed else crit["remediation"],
        }
        checklist_results.append(entry)
        if not passed:
            missing_items.append(entry)

    readiness_score = round((earned_points / max(1, total_points)) * 100)
    if readiness_score >= 85:
        grade_badge = "Recruiter-Ready Portfolio Repository"
    elif readiness_score >= 60:
        grade_badge = "Good Foundation — Fill Missing Operational Sections"
    else:
        grade_badge = "Needs README Hardening Before Adding to Resume"

    skeleton_md = build_readme_skeleton(
        repo_name=effective_repo_name,
        repo_summary=effective_summary,
        tech_stack=effective_stack,
        github_handle=effective_handle,
    )

    return {
        "repo_name": effective_repo_name,
        "summary": {
            "readiness_score": readiness_score,
            "grade_badge": grade_badge,
            "passed_count": sum(1 for c in checklist_results if c["passed"]),
            "missing_count": len(missing_items),
            "total_checks": len(checklist_results),
            "word_count": len([w for w in raw.split() if w]),
        },
        "checklist": checklist_results,
        "missing_items": missing_items,
        "generated_readme_skeleton": skeleton_md,
    }
