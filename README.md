# AI Campus Placement Agent

> **Language / भाषा:** **English** | [हिन्दी (Hindi)](README.hi.md) &nbsp;|&nbsp; **Contributing:** [English](CONTRIBUTING.md) | [हिन्दी](CONTRIBUTING.hi.md)

[![CI](https://github.com/deepikagandla74/ai-campus-placement-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/deepikagandla74/ai-campus-placement-agent/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11 | 3.12](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)](pyproject.toml)
[![Open Source](https://img.shields.io/badge/Open%20Source-Yes-success.svg)](https://github.com/deepikagandla74/ai-campus-placement-agent)

AI Campus Placement Agent is an open-source Flask application that helps students prepare for campus recruitment. It combines resume analysis, job-description matching, skill-gap insights, study planning, interview practice, application tracking, and placement-report exports.

This project is independently developed and is part of Nexus Spring of Code (NSoC) 2026 - Winter Edition.

## Highlights

- Upload a PDF or DOCX resume, or use resume text directly.
- Compare resume content with a target job description and highlight matched or missing keywords.
- Review deterministic ATS-style resume scoring and section-level improvement guidance.
- Identify prioritized skill gaps and generate a personalized six-week preparation roadmap.
- Practice technical, behavioral, and HR interview questions, including optional timed answers.
- Prepare introduction scripts and STAR stories, and practice campus group discussions.
- Compare offer CTC and estimated in-hand salary.
- Track placement applications and export placement reports in PDF, Markdown, or JSON.
- Try the platform through demo mode without an API key.
- Use a responsive interface with light/dark themes and PWA support.

## Quick Start

### Make shortcuts

Use GNU Make when available:

```bash
make setup
make run
make test
make test-js
make lint
make clean
```

The local server starts at `http://127.0.0.1:5000` by default.

### Manual setup

```bash
python -m venv .venv
```

Activate the environment:

- Windows Command Prompt: `.venv\Scripts\activate.bat`
- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- Linux/macOS: `source .venv/bin/activate`

Then install and run:

```bash
python -m pip install -r requirements.txt
copy .env.example .env       # Windows Command Prompt
cp .env.example .env         # Linux/macOS
python app.py
```

For pinned, hashed setup:

```bash
make setup
```

On Windows without GNU Make, run the equivalent Python and npm commands directly.

### Environment configuration

Copy `.env.example` to `.env` and configure the settings you need. Core options include:

- `FLASK_SECRET_KEY`: required in production; use a strong random value.
- `GEMINI_API_KEY`: enables hosted Gemini features.
- `LLM_PROVIDER`: select a configured AI provider, or use the offline/test stub.
- `DATABASE_URL`: leave unset for local SQLite, or configure PostgreSQL.
- `APP_BASE_URL`, `ALLOWED_HOSTS`, and proxy settings: configure for deployed environments.

Demo mode is available at `/demo` and does not require an API key. For all environment options, see [.env.example](.env.example).

## Core Workflows

### Resume analysis

The application extracts resume text from PDF or DOCX uploads and supports deterministic section and ATS-style scoring. The in-context keyword view compares resume text with a target job description and identifies matched and missing terms.

### Job matching and skill gaps

Job matching compares candidate evidence with role requirements. Skill-gap results can prioritize missing skills and learning areas and feed the placement preparation roadmap.

### Study roadmap

The roadmap provides a six-week, role-oriented preparation plan based on the candidate profile and analysis results.

### Interview practice

The interview module supports technical, behavioral, and HR practice. Optional timed-answer mode can enforce per-question countdowns and include pacing information in feedback.

### Additional preparation tools

The project also includes:

- A "Tell Me About Yourself" introduction builder and practice coach.
- STAR story and behavioral interview-answer banks.
- Campus group-discussion practice and feedback.
- Company-specific preparation data and role skill templates.
- Application-tracking history.
- CTC and estimated in-hand salary comparison.
- PDF, Markdown, and JSON placement-report exports.
- A resume-template gallery/export workflow.

## Architecture

The application uses a coordinated multi-agent workflow:

1. The coordinator receives the candidate/resume context and target role or job description.
2. Specialized agents handle resume analysis, job matching, skill gaps, roadmaps, and interviews.
3. Validated results are combined for the dashboard and report workflows.
4. Local data is stored in SQLite by default; PostgreSQL may be used when configured.

For detailed system diagrams and component documentation, see [System Architecture](docs/architecture.md). Architecture choices are recorded in [Architecture Decision Records](docs/adr/README.md).

```mermaid
graph TD
    Student --> Flask[Flask application]
    Flask --> Coordinator[Coordinator agent]
    Coordinator --> Resume[Resume agent]
    Coordinator --> Match[Job match agent]
    Coordinator --> Gaps[Skill gap agent]
    Coordinator --> Roadmap[Roadmap agent]
    Coordinator --> Interview[Interview agent]
    Resume --> Dashboard[Dashboard and reports]
    Match --> Dashboard
    Gaps --> Dashboard
    Roadmap --> Dashboard
    Interview --> Dashboard
    Flask --> Database[(SQLite or PostgreSQL)]
```

## Tech Stack

- **Backend:** Python 3.11+, Flask, SQLite/PostgreSQL
- **Frontend:** HTML5, CSS3, JavaScript modules, Bootstrap 5.3
- **AI:** Gemini and pluggable/local provider support
- **Documents:** PyPDF2, python-docx, ReportLab
- **Testing:** pytest, Vitest, ESLint, Stylelint
- **Quality:** flake8, Black, mypy

## Testing

Run the Python suite:

```bash
python -m pytest
```

Run JavaScript tests:

```bash
npm test
```

Run configured lint checks:

```bash
make lint
```

On CI, test environment variables and exact commands are documented in [CONTRIBUTING.md](CONTRIBUTING.md).

## Project Structure

```text
app.py                Flask application entry point
agents/               Specialized AI agents
blueprints/           Feature blueprints
routes/               Application and API routes
browser_extension/    Job-description browser extension
data/                 Role, company, and application datasets
docs/                 Architecture and operational documentation
locales/              Internationalization catalogs
scripts/              Maintenance and quality scripts
static/               CSS, JavaScript, icons, PWA assets
templates/            HTML templates
tests/                Python and JavaScript tests
utils/                Backend support and report utilities
```

## Deployment

The project supports local Flask/Gunicorn execution, Docker/Docker Compose, PostgreSQL, and serverless-oriented deployment configurations.

- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md)
- [Serverless Guide](docs/SERVERLESS.md)
- [Campus Deployment Playbook](docs/CAMPUS_DEPLOYMENT_PLAYBOOK.md)
- [Reverse Proxy and Host Security](docs/REVERSE_PROXY_AND_HOST_SECURITY.md)
- [Production Incident Runbook](docs/RUNBOOK.md)

Production deployments must configure strong secrets and should use managed/persistent storage when required. Never commit `.env` or real credentials.

## API

The application exposes REST and versioned API routes. Reference documentation is available in:

- [API Endpoints Reference](docs/API_ENDPOINTS_REFERENCE.md)
- [API Versioning](docs/API_VERSIONING.md)
- [OpenAPI document](docs/openapi.json)

## Privacy and Security

- Resume and candidate data handling should be reviewed before production use.
- Candidate consent and optional PII redaction are supported as described in the application privacy documentation.
- CSRF protection, session security controls, upload validation, and security scanning are included.
- For operational security details, see [Security and Sandbox Model](docs/SECURITY_AND_SANDBOX_MODEL.md), [Static Security Analysis](docs/STATIC_SECURITY_ANALYSIS.md), and [Dependency Security](docs/DEPENDENCY_SECURITY.md).

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for environment setup, issue selection, branch and commit conventions, testing, and pull-request requirements.

- [Contributing in Hindi](CONTRIBUTING.hi.md)
- [First-time contributor checklist](docs/FIRST_TIME_CONTRIBUTOR_CHECKLIST.md)
- [Pull request template](.github/PULL_REQUEST_TEMPLATE.md)
- [Bug report template](.github/ISSUE_TEMPLATE/bug_report.md)
- [Feature request template](.github/ISSUE_TEMPLATE/feature_request.md)

When changing README or contribution documentation, keep the corresponding Hindi document synchronized where practical.

## Community

Community contributors are acknowledged in [CONTRIBUTORS.md](CONTRIBUTORS.md). The roster tracks merged contributions and is also used by the application's contributor page.

<a href="https://github.com/deepikagandla74/ai-campus-placement-agent/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=deepikagandla74/ai-campus-placement-agent" alt="AI Campus Placement Agent contributors" />
</a>

- [Support Guide](SUPPORT.md)
- [Issue Tracker](https://github.com/deepikagandla74/ai-campus-placement-agent/issues)
- [Authors](AUTHORS.md)

## Troubleshooting

| Issue | Likely cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError` | Virtual environment or dependencies are missing | Activate `.venv` and install requirements |
| Weak/default Flask secret warning | Secret key is missing or placeholder | Set a strong `FLASK_SECRET_KEY` in `.env` |
| Port 5000 is occupied | Another process is using the port | Stop that process or configure another port |
| AI features are unavailable | Provider/API configuration is missing | Configure the provider and key, or use demo/stub mode |
| SQLite database is locked | Multiple processes or stale locks | Stop extra instances and run `python scripts/clean_local_artifacts.py --apply` |
| `make` is not recognized on Windows | GNU Make is not installed | Use the manual Python/npm commands in this README |

See [SUPPORT.md](SUPPORT.md) and [Troubleshooting/Runbook documentation](docs/RUNBOOK.md) for more detail.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).

If you find this repository useful, please consider giving it a star.
