# Test Coverage & Threshold Guide

CI measures test coverage on `agents/` and `utils/` using `pytest-cov` and enforces a minimum line coverage threshold.

## Where the Threshold & Exclusions Live

Both the coverage exclusions and minimum threshold are configured in [`pyproject.toml`](../pyproject.toml):

- `[tool.coverage.run]` (`omit`): Excludes `tests/*`, `scripts/*`, `htmlcov/*`, `backups/*`, `uploads/*`, `docs/*`, `api/index.py`, and `wsgi.py`.
- `[tool.coverage.report]` (`fail_under`): Sets the minimum coverage percentage (currently `65`).

## Running Coverage Locally

```bash
pytest --cov=agents --cov=utils --cov-report=term-missing --cov-report=xml:coverage.xml
python scripts/check_coverage.py --xml coverage.xml --pyproject pyproject.toml
```

## Updating the Threshold

1. Edit `fail_under` under `[tool.coverage.report]` in `pyproject.toml`.
2. Update the coverage badge in `README.md` to match the new threshold.

## Pull Request Reports

On every pull request, CI (`matrix-testing` on Python 3.11) runs `scripts/check_coverage.py`, writes the summary to the GitHub Actions job summary, and posts/updates a **Test Coverage Summary** comment on the pull request. If coverage drops below `fail_under`, the CI check fails.
