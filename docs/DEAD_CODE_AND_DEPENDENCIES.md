# Dead Code & Dependency Hygiene Guide (Vulture & Deptry)

CI enforces dead-code and dependency checks using **Vulture** (`vulture`) and **Deptry** (`deptry`), orchestrated by [`scripts/check_dead_code.py`](../scripts/check_dead_code.py). Existing legacy items and known framework false positives are recorded in baseline files so CI fails whenever **new** unused code, unused imports, unreachable blocks, or missing/unused dependencies are introduced (#1144).

## Tools & Configuration

| Tool | Scope | Configuration | Baseline / Allowlist |
|---|---|---|---|
| **Vulture** | Unused functions, methods, classes, variables, attributes, imports, and unreachable code (`--min-confidence 60`) | `pyproject.toml` `[tool.vulture]` | `.vulture-whitelist.py` (false positives), `.vulture-baseline.json` (legacy baseline) |
| **Deptry** | Missing runtime dependencies (`DEP001`), unused declared dependencies (`DEP002`), transitive imports (`DEP003`), misplaced dev dependencies (`DEP004`) | `pyproject.toml` `[tool.deptry]` | `.deptry-baseline.json` (legacy baseline) |

## Running Checks Locally

Install dev dependencies and run the same baseline gate executed by CI:

```bash
pip install -r requirements.txt vulture deptry
python scripts/check_dead_code.py
```

Run an individual scanner when iterating on one area:

```bash
python scripts/check_dead_code.py --vulture-only
python scripts/check_dead_code.py --deptry-only
```

To inspect raw findings without baseline filtering:

```bash
python -m vulture --min-confidence 60 agents blueprints db routes scripts services utils tests config.py gunicorn.conf.py seed.py test.py wsgi.py .vulture-whitelist.py
python -m deptry .
```

## Handling False Positives

**Never add real dead code to a whitelist or baseline just to bypass CI.** Remove genuinely unused imports, variables, or helpers instead. Only suppress verified false positives:

### Vulture False Positives (`.vulture-whitelist.py` & `pyproject.toml`)
Common false positives include Flask route/error handlers, Gunicorn configuration hooks (`gunicorn.conf.py`), WSGI entrypoints, backwards-compatibility module re-exports (`db/connection.py`), and monkeypatch targets referenced dynamically by tests (`agents/bullet_agent.py`).

1. For decorator/hook patterns repo-wide (such as `@*.route`, `@field_validator`, or `unittest` lifecycle hooks `setUp`/`tearDown`), add the pattern to `ignore_decorators` or `ignore_names` under `[tool.vulture]` in [`pyproject.toml`](../pyproject.toml).
2. For individual symbols referenced externally or dynamically, add an attribute access on `_ref` with a justification comment in [`.vulture-whitelist.py`](../.vulture-whitelist.py):
   ```python
   # Justification explaining why this symbol is intentionally used dynamically
   _ref.my_dynamic_symbol
   ```
   Using `_ref.<symbol>` prevents `flake8` `F821` undefined-name failures while signaling usage to Vulture.

### Deptry False Positives (`pyproject.toml [tool.deptry]`)
1. **Package-to-import aliases** (e.g. `beautifulsoup4` -> `bs4`, `google-genai` -> `google`): map them under `[tool.deptry.package_module_name_map]` in [`pyproject.toml`](../pyproject.toml).
2. **Runtime CLI tools & servers** (e.g. `gunicorn`, `flake8`, `black`, `pytest-cov`, `vulture`, `deptry`): list under `[tool.deptry.per_rule_ignores]` `DEP002`.
3. **Optional `try/except ImportError` runtime extras** (e.g. `pdf2image`, `pytesseract`, `cryptography`, `sentry_sdk`, `psycopg`): list under `[tool.deptry.per_rule_ignores]` `DEP001`.
4. **Known Flask transitive imports or test-only dev imports**: managed via `DEP003` and `DEP004` in `[tool.deptry.per_rule_ignores]`.

## Managing & Pruning Baselines

[`scripts/check_dead_code.py`](../scripts/check_dead_code.py) matches findings using line-invariant keys (`(path, kind, symbol)` for Vulture; `(rule, module, path)` for Deptry), so editing unrelated lines in a file will not break baseline matching.

When you intentionally clean up baselined dead code or resolve legacy dependency gaps, refresh the JSON baselines cleanly and inspect the diff:

```bash
python scripts/check_dead_code.py --update-baseline
git diff .vulture-baseline.json .deptry-baseline.json
```

Only deletions (resolved entries) or verified legacy adjustments should appear in baseline updates during normal feature PRs.

## Initial Cleanup & Follow-Up Inventory (#1144)

### Cleaned in Initial Adoption
- Removed unused imports across `agents/bullet_agent.py`, `agents/coding_agent.py`, `agents/coding_practice_agent.py`, `agents/coordinator_schema.py`, `agents/job_recommendation_agent.py`, `agents/linkedin_agent.py`, `agents/outreach_agent.py`, `agents/project_deep_dive_agent.py`, `agents/role_prep_agent.py`, `agents/self_introduction_agent.py`, `db/reports.py`, and `wsgi.py`.
- Removed unused exception variable bindings (`as e`) in `utils/job_url_extractor.py` and `utils/resume_link_service.py`.

### Tracked Follow-Up Cleanups (Baselined)
- **Dependency manifests (`.deptry-baseline.json`)**: Declare `requests`, `pydantic`, `jsonschema`, `pypdf`, and `psycopg2-binary` consistently across `pyproject.toml` and `requirements.txt`, and evaluate test-only optional extras (`Pillow`, `jinja2`, `playwright`).
- **Legacy route/module imports & helpers (`.vulture-baseline.json`)**: Prune legacy duplicated imports in `routes/*.py`, verify whether unreferenced helpers in `utils/` (e.g. `CoordinatorResponseSchema`, `BackupRetentionError`, `get_inactive_account_audit_logs`, `purge_stale_or_expired_entries`) are needed externally or removable, and fix unreachable statements flagged in `routes/analysis.py` and `utils/database.py`.
