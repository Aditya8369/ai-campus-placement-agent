# Anonymous Feature Usage Counters

Anonymous usage counters are **off by default** (`consent_enabled: false`) and only start recording after explicit user consent.

## What Is Counted
Only aggregate integer totals for fixed feature event names in `ALLOWED_FEATURE_EVENTS` (`utils/anonymous_usage_counters.py`):
- `resume_analysis`
- `demo_mode`
- `ats_score`
- `job_match`
- `skill_gap`
- `learning_roadmap`
- `mock_interview`
- `coding_practice`
- `aptitude_test`
- `gd_practice`
- `cover_letter`
- `linkedin_analyzer`
- `github_analyzer`
- `export_report`

## What Is Never Collected
- No resume text, job descriptions, or uploaded filenames
- No user names, emails, session IDs, cookies, or IP addresses
- No timestamps or per-user histories

## Viewing Aggregated Counts (Maintainers)
```bash
python scripts/view_usage_counters.py
```
To output JSON:
```bash
python scripts/view_usage_counters.py --json
```
