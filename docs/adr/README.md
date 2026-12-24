# Architecture Decision Records (ADRs)

This directory captures significant architectural, storage, AI provider, and security decisions made in the **AI Campus Placement Agent** so contributors and maintainers can understand *why* the system is structured the way it is—without having to dig through closed issues or pull requests.

- **ADR Template:** [`docs/adr/template.md`](template.md)
- **Contributor Guidance (When to Add an ADR):** [`CONTRIBUTING.md#architecture-decision-records-adrs`](../../CONTRIBUTING.md#architecture-decision-records-adrs)
- **System Architecture Overview:** [`docs/architecture.md`](../architecture.md)

---

## ADR Index

| ID | Decision Title | Status | Area | Key Modules / Docs |
| :--- | :--- | :--- | :--- | :--- |
| [ADR-0001](0001-sqlite-default-storage-with-optional-postgres.md) | Local-First SQLite Storage (`WAL`, Foreign Keys) with Optional PostgreSQL Backend | Accepted | Storage | `db/connection.py`, `utils/persistent_db.py`, `db/migrations.py` |
| [ADR-0002](0002-pluggable-llm-provider-and-coordinator-pattern.md) | Pluggable LLM Provider Layer & Single-Call `CoordinatorAgent` Delegation | Accepted | AI Providers | `utils/llm/`, `agents/coordinator.py`, `utils/gemini.py` |
| [ADR-0003](0003-deterministic-scoring-with-ai-scoped-to-feedback.md) | Deterministic Scoring & Rule-Based Fallbacks with AI Scoped to Feedback | Accepted | Architecture / AI | `docs/SCORE_CONSISTENCY.md`, `utils/aptitude_service.py` |
| [ADR-0004](0004-privacy-first-pii-redaction-encryption-and-csrf-security.md) | Privacy-First PII Redaction, Resume Encryption, CSRF, SSRF & SQL Sandbox Controls | Accepted | Security | `utils/csrf.py`, `utils/resume_crypto.py`, `docs/SECURITY_AND_SANDBOX_MODEL.md` |
| [ADR-0005](0005-modular-flask-application-factory-and-feature-blueprints.md) | Modular Flask Application Factory (`create_app`) & Feature Blueprints | Accepted | Architecture | `routes/__init__.py`, `blueprints/`, `routes/` |

---

## How ADRs Are Maintained

1. **Immutable History:** Existing accepted ADRs are not silently rewritten to contradict history. When a major decision changes, create a new ADR and mark the old record `Superseded by ADR-YYYY`.
2. **Keep Code & Docs Linked:** Reference exact modules, configuration keys, and tests so future maintainers can verify assumptions directly.
3. **Review Before Merge:** Architectural changes in PRs should link to their accompanying ADR when applicable (see [`CONTRIBUTING.md`](../../CONTRIBUTING.md#architecture-decision-records-adrs)).
