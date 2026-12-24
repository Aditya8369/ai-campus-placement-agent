# Translation Guide (`locales/*.json`)

This guide explains how to add, update, and verify translations for **AI Campus Placement Agent**.

## Where Translation Files Live

All locale files are stored in the `locales/` directory as flat UTF-8 JSON objects (for example `locales/en.json`, `locales/hi.json`, `locales/es.json`, `locales/bn.json`, `locales/gu.json`, `locales/kn.json`, `locales/ml.json`, `locales/mr.json`, `locales/or.json`, `locales/pa.json`, `locales/ta.json`, `locales/te.json`).

`locales/en.json` is the canonical source of truth for translation keys.

## Adding or Updating a Key

1. Add the English key and fallback value in `locales/en.json` using snake_case naming (for example `feature_tracking_title`).
2. Reference the key in Jinja templates via `_t('key_name', 'English fallback')`.
3. Add the corresponding translated string to each `locales/<code>.json` file.
4. Preserve placeholders (such as `{name}` or `{count}`), HTML entities, and punctuation exactly.

## Verifying Parity & Valid JSON

Run a quick parity check locally before opening a PR:

```bash
python -c "import json, pathlib; en = json.loads(pathlib.Path('locales/en.json').read_text(encoding='utf-8')); [print(p.name, 'missing:', len(set(en)-set(json.loads(p.read_text(encoding='utf-8'))))) for p in sorted(pathlib.Path('locales').glob('*.json')) if p.name!='en.json']"
```

## Review Guidelines

- Keep translations concise so buttons, badges, and navbar links do not overflow on mobile (`375px`) viewports.
- Avoid machine-translated jargon for domain terms such as ATS, CGPA, backlog, or CTC where the English acronym is standard in campus placements.
- One PR per locale (or one PR for a single key added across locales) is easiest to review.
