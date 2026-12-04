# Weak Phrasing Linter Rules

The weak phrasing linter (`utils/weak_phrasing_linter.py`) runs **100% locally** using deterministic pattern rules without making any AI API calls. Results are instant and repeatable.

## Rules Reference

| Rule ID | Rule Name | What It Detects | Example Flagged Sentence | Suggested Replacement |
|---|---|---|---|---|
| `passive_voice` | Passive Voice | Passive constructions (`was`/`were`/`is`/`are`/`been` + past participle, e.g., `was developed by`, `were built`) | `The API was built by me using Flask.` | `Built the API using Flask.` |
| `filler_phrase` | Filler Phrase | Weak filler openings and wordy phrases (`responsible for`, `worked on/with`, `helped with`, `assisted with`, `duties included`, `tasked with`, `involved in`, `in order to`) | `Responsible for developing REST APIs.` | `Developed REST APIs.` |
| `first_person_pronoun` | First-Person Pronoun | First-person pronouns (`I`, `me`, `my`, `mine`, `we`, `our`, `ours`, `us`) | `I built a dashboard for my team.` | `Built a dashboard for the team.` |
| `inconsistent_tense` | Inconsistent Tense | Bullet points whose opening verb tense (`present` vs. `past`) conflicts with the dominant tense in the resume | `Develops automated tests for APIs.` *(when other bullets use past tense)* | `Developed automated tests for APIs.` |
| `repeated_opening_verb` | Repeated Opening Verb | Opening action verbs repeated 3 or more times across bullet points | `Built the login service.` *(repeated 3+ times)* | `Engineered the login service.` |

## API Endpoint

- **`POST /api/resume/lint-phrasing`**: Accepts JSON `{"text": "..."}` and returns `{ "success": true, "is_clean": bool, "total_findings": int, "counts_by_rule": {...}, "findings": [...] }`.
- **`GET /resume/phrasing-linter`**: Interactive UI page for checking resume phrasing locally.
