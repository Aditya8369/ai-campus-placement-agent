# First-Time Contributor Checklist

Use this quick checklist before opening a pull request to **AI Campus Placement Agent** so CI passes on the first try.

## Before You Code

- [ ] Read the full issue description and confirm the expected scope.
- [ ] Sync `main` with `upstream/main` and create a fresh branch (e.g., `fix/issue-1234` or `feat/short-name`).
- [ ] Keep the PR strictly scoped to one issue — avoid unrelated formatting churn.

## Pre-PR Verification Commands

| Check | Command |
| :--- | :--- |
| Python tests | `python -m pytest -v` (or targeted `python -m pytest tests/test_<area>.py`) |
| Python syntax | `python -m py_compile <changed_file.py>` |
| Python lint/format | `flake8 .` and `black --check .` |
| JS tests | `npm test` (or `npm run test:all`) |
| JS/CSS lint | `npm run lint:js` and `npm run lint:css` |
| JSON validation | `python -c "import json, pathlib; json.loads(pathlib.Path('<file.json>').read_text(encoding='utf-8'))"` |

## Common CI Traps

1. **Missing translation keys or invalid JSON**: Always validate `locales/*.json` and `data/*.json` as UTF-8 JSON and preserve placeholders like `{time}` or `{name}`.
2. **Duplicate or misspelled filenames**: Run `python scripts/check_duplicate_templates.py` if you add or rename templates.
3. **Bootstrap 5 spacing classes**: Do not use Tailwind-style `.5` utilities (`p-1.5`, `px-1.5`, `py-1.5`) — use valid Bootstrap 5 classes (`0`–`5`).
4. **Dark mode contrast**: Test changes with `[data-bs-theme="dark"]` and avoid hardcoded `bg-white` / `text-dark` without dark-mode overrides.
5. **Accessibility**: External `target="_blank"` links need `rel="noopener noreferrer"`, form errors need `role="alert"`, and icon-only buttons need `aria-label`.
6. **CRLF line endings on Windows**: Check `git diff --stat` before committing so you don't accidentally rewrite unchanged lines.

## Opening the PR

- [ ] Reference the issue in the PR body using `Closes #<number>`.
- [ ] Summarize what changed and list the exact checks/tests you ran.
- [ ] Confirm `git status` shows no untracked temporary files or local artifacts.
