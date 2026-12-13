# Contributing a Company Guide (No Code Changes Required)

You can add or update a company hiring and interview preparation guide in **AI Campus Placement Agent** by editing only JSON data files in the `data/` directory—no Python, HTML, or JavaScript changes are needed.

---

## 1. Where Company Data Lives

Depending on what you are contributing, edit one or both of the following JSON files:

- **`data/companies.json`**: Main company hiring guide profiles (overview, hiring process, technical/HR rounds, required skills, eligibility criteria, and verified source metadata).
- **`data/company_interview_prep.json`**: Interview preparation breakdowns (typical rounds, commonly tested topics, and preparation tips).
- **`data/company_contribution_template.json`**: Reference template showing the expected structure for `data/company_interview_prep.json`.

> **Tip:** You do not need to modify any files in `routes/`, `utils/`, `services/`, or `templates/`. The application automatically loads new entries from `data/`.

---

## 2. Example Entries

### A. Hiring Guide Entry (`data/companies.json`)

Add a new top-level key using the canonical company name inside `data/companies.json`:

```json
{
  "AcmeTech": {
    "overview": "AcmeTech is a cloud infrastructure and developer tools company known for distributed systems, API platforms, and campus hiring for SDE-1 roles.",
    "hiring_process": "Online Assessment -> Technical Interview 1 -> Technical Interview 2 -> HR & Cultural Fit",
    "technical_rounds": "Round 1 covers 2 DSA problems (arrays, graphs, dynamic programming). Round 2 focuses on OOP, DBMS indexing, OS concurrency, and resume project deep-dives.",
    "hr_rounds": "Behavioral questions using the STAR method, teamwork scenarios, and interest in AcmeTech's engineering culture.",
    "frequent_topics": [
      "Data Structures & Algorithms",
      "System Design Basics",
      "DBMS & SQL",
      "Operating Systems"
    ],
    "required_skills": [
      "Python or Java or C++",
      "Problem Solving",
      "SQL",
      "Git"
    ],
    "prep_tips": "Practice medium-level graph and DP problems, review time/space complexity, and be ready to explain trade-offs in your resume projects.",
    "eligibility": "Minimum 7.0 CGPA, 0 active backlogs, open to CS, IT, and ECE branches.",
    "last_updated": "2026-12-11",
    "source_name": "AcmeTech Careers",
    "source_url": "https://careers.acmetech.example.com/students",
    "min_cgpa": 7.0,
    "max_backlogs": 0,
    "branches": ["CS", "IT", "ECE"],
    "eligibility_source": "Campus Placement Cell Circular 2026"
  }
}
```

### B. Interview Prep Entry (`data/company_interview_prep.json`)

Add a matching entry in `data/company_interview_prep.json` (following `data/company_contribution_template.json`):

```json
{
  "AcmeTech": {
    "company_name": "AcmeTech",
    "typical_rounds": [
      "Round 1: Online Assessment (Coding + Quantitative/Logical Aptitude)",
      "Round 2: Technical Interview 1 (Data Structures, Algorithms & Core CS)",
      "Round 3: Technical Interview 2 (System Design, Resume Projects & Live Debugging)",
      "Round 4: HR & Cultural Fit Interview (Behavioral, Leadership & Alignment)"
    ],
    "commonly_tested_topics": [
      "Data Structures & Algorithms (Trees, Graphs, Dynamic Programming)",
      "Object-Oriented Programming (OOP Principles & Design Patterns)",
      "Database Management Systems (DBMS, Indexing & SQL Queries)",
      "Operating Systems (Processes, Threads, Memory Management)"
    ],
    "preparation_tips": [
      "Articulate your problem-solving thoughts aloud before jumping into code.",
      "State time and space complexity upfront for both brute-force and optimal approaches.",
      "Use the STAR (Situation, Task, Action, Result) method for all behavioral questions."
    ],
    "last_updated": "2026-12-11",
    "community_contributed": true
  }
}
```

---

## 3. Required & Optional Fields

### `data/companies.json` (validated against `data/schemas/company.schema.json`)

| Field | Type | Required | Description |
|---|---|---|---|
| `overview` | `string` | Yes | Summary of the company and engineering culture (minimum 10 characters). |
| `hiring_process` | `string` | Yes | Step-by-step recruitment stages. |
| `technical_rounds` | `string` | Yes | Breakdown of coding, system design, or domain questions. |
| `hr_rounds` | `string` | Yes | Behavioral and cultural fit expectations. |
| `frequent_topics` | `list[string]` | Yes | Non-empty list of commonly tested topics. |
| `required_skills` | `list[string]` | Yes | Non-empty list of essential technical/soft skills. |
| `prep_tips` | `string` | Yes | Actionable preparation advice for candidates. |
| `eligibility` | `string` | Yes | Human-readable summary of CGPA, backlog, and branch rules. |
| `last_updated` | `string` | Yes | Strict ISO 8601 date (`YYYY-MM-DD`, e.g. `2026-12-11`). |
| `source_name` | `string` | Yes | Name of the reference source (e.g. `Google Careers`). |
| `source_url` | `string` | Yes | Valid `http://` or `https://` URL to the reference source. |
| `min_cgpa` | `number` | No | Minimum CGPA threshold (e.g. `7.0`). |
| `max_backlogs` | `integer` | No | Maximum allowed active backlogs (e.g. `0`). |
| `branches` | `list[string]` | No | Eligible branches (e.g. `["All"]` or `["CS", "IT", "ECE"]`). |
| `eligibility_source` | `string` | No | Source note for eligibility criteria. |

> **Unique Company Names:** Company keys must be unique (case-insensitively). Duplicate keys or case-insensitive duplicates will fail validation.

### `data/company_interview_prep.json`

- `company_name` (`string`, required): Display name of the company.
- `typical_rounds` (`list[string]`, required): Non-empty ordered list of interview stages.
- `commonly_tested_topics` (`list[string]`, required): Non-empty list of key technical domains.
- `preparation_tips` (`list[string]`, required): Non-empty list of actionable tips.
- `last_updated` (`string`, required): Strict ISO 8601 date (`YYYY-MM-DD`).
- `community_contributed` (`boolean`, optional): Set to `true` for community submissions.

---

## 4. Source Expectations

To keep placement guidance accurate and trustworthy:

1. **Use Official or Verifiable Sources**: Prefer official company careers pages, university campus placement circulars, or official engineering blogs.
2. **Avoid Unverified Rumors**: Do not submit speculative cutoff numbers, leaked/confidential test questions, or paywalled/unattributed blog scrapes.
3. **Provide Working URLs**: `source_url` must use `http://` or `https://` and resolve cleanly without broken links.
4. **Keep Dates Current**: Set `last_updated` to the actual `YYYY-MM-DD` date you verified the information.

---

## 5. Validation Steps

Before opening a pull request, run the built-in validators to catch JSON syntax errors, missing fields, duplicate company names, invalid dates, or broken URLs:

```bash
# 1. Validate all standard company JSON files in data/
python utils/company_data_validator.py

# 2. Or use the scripts runner (with optional live URL check)
python scripts/validate_company_data.py --live

# 3. Or run via Flask CLI
flask validate-company-data

# 4. Run the automated schema test suite
pytest tests/test_companies_schema.py
```

If any check fails, the validator prints the exact file, company name, field name, and recommended fix. Once all checks pass, commit your JSON changes and open a pull request.
