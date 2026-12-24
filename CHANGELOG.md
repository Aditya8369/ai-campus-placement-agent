# Changelog

All notable changes to the AI Campus Placement Agent project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **Semantic Versioning & Automated Releases (`#2228`)**: Added `utils/version.py` reading `APP_VERSION` / `pyproject.toml`, exposed the running version in `/healthz`, `/health`, `/api/health`, and application footers, added `.github/workflows/release.yml` to create GitHub Releases with generated notes only on strict `vX.Y.Z` tags, and documented release steps in `CONTRIBUTING.md`.

### Changed
- **JSON Export Versioning (`#2006`)**: Added explicit top-level `schema_version` fields across exported JSON formats (Placement Readiness Reports `"1.0"`, Personal Student Data Export `"1.0.0"`, Mock Interview Transcripts `"1.0"`, Coding Practice Solutions `"1.0"`, Question Journal `"1.0"`, and Offer Clause Checklist `"1.0"`), added JSON Schema Draft-07 validation specs under `data/schemas/`, and documented the breaking-change version-bump + changelog policy in `docs/JSON_REPORT_EXPORT_SCHEMA.md`.

## [1.0.0] - 2026-12-24

### Added
- Initial open source project structure
- Multi-agent architecture with Coordinator, Resume, JobMatch, SkillGap, Roadmap, and Interview agents
- Flask web application with responsive UI
- PDF resume parsing and analysis
- Job description matching and scoring
- Skill gap analysis with prioritized learning paths
- 6-week study roadmap generation
- Interactive mock interview simulator with real-time evaluation
- PDF report generation using ReportLab
- Company profiles for major tech companies (Google, Microsoft, Amazon, TCS, Infosys, Accenture, Capgemini, Wipro)
- SQLite database for analysis and interview session persistence
- Comprehensive documentation (README, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY)
- GitHub Actions CI/CD pipeline
- Issue and pull request templates
- Docker support (via Dockerfile)
- Python package configuration (pyproject.toml)

### Security
- Input validation for file uploads
- Environment variable management for API keys
- Security policy documentation
