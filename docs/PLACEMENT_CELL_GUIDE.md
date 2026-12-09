# Placement Cell Hosting & Administration Guide

This guide is written for **non-developer placement cell coordinators and college administrators** who want to host, customize, and maintain the AI Campus Placement Agent for their students.

---

## 1. Hosting & Deploying the App

You can host the application on a college server, a cloud platform (such as Render, Railway, or Vercel), or using Docker.

### Step 1: Prepare Settings (`.env`)
1. Copy the sample settings file `.env.example` and rename the copy to `.env`.
2. Open `.env` in any plain-text editor (Notepad, TextEdit, or VS Code) and set:
   - **`FLASK_SECRET_KEY`**: Type a long random passphrase (required in production so student login sessions stay secure).
   - **`AI_PROVIDER`** and **API Key** (choose one option below).

### Step 2: Choose an AI Provider & Set API Keys
- **Option A — Google Gemini (Cloud AI, default):**
  - Set `AI_PROVIDER=gemini` and paste your key in `GEMINI_API_KEY=...`.
- **Option B — Ollama (Local / On-Campus AI):**
  - If your college requires all data to stay inside your campus network, install Ollama on your server and set `AI_PROVIDER=ollama` (no external API key needed).
- **Option C — No-AI / Deterministic Mode:**
  - Leave `GEMINI_API_KEY` blank or set `AI_PROVIDER=none`. The app will still run deterministic ATS resume scoring, skill checklists, sample demo mode, and practice tools without calling an external AI service.

### Step 3: Start the App
- **Standard Python host:** `python app.py` (or `gunicorn wsgi:app` in production).
- **Docker host:** `docker compose up -d` (see [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for server details).

---

## 2. How to Change Company Data (Step-by-Step for Non-Developers)

You do **not** need to edit any Python code to add or update companies visiting your campus:

1. Open `data/companies.json` in a text editor (or open `data/company_contribution_template.json` to see an example entry).
2. Copy an existing company block (from `{` to `}`) and paste it inside the list/object, making sure there is a comma `,` between entries and no trailing comma after the last entry.
3. Update the company name, hiring rounds, eligibility notes, and sample questions in plain English inside the `"quotes"`.
4. Save the file.
5. *(Optional verification)* Ask your IT team or run `python scripts/validate_company_data.py` to confirm there are no typos in the JSON formatting.
6. Refresh/restart the app for the updated company list to appear for students.

---

## 3. Complete Reference of Editable Data Files (`data/`)

All customizable content lives inside the `data/` folder:

### Company, Role & Campus Eligibility Data (JSON)
| File | Purpose | Format |
|---|---|---|
| `data/companies.json` | Core company profiles, interview rounds, and recruitment tiers | JSON |
| `data/company_interview_prep.json` | Company-specific interview preparation tips and focus areas | JSON |
| `data/company_dsa_weights.json` | Relative DSA topic importance weights per company | JSON |
| `data/company_contribution_template.json` | Starter template for adding a new company entry | JSON |
| `data/campus_jobs.json` | Campus job postings, deadlines, and eligibility listings | JSON |
| `data/eligibilty_rules.json` | Branch, CGPA, and backlog eligibility rules | JSON |
| `data/role_templates.json` | Target job role profiles and expected skill sets | JSON |
| `data/roles/data_analyst.json` | Role-specific guide and skills for Data Analyst | JSON |
| `data/roles/software_developer.json` | Role-specific guide and skills for Software Developer | JSON |
| `data/roles/web_developer.json` | Role-specific guide and skills for Web Developer | JSON |
| `data/branches.json` | Academic departments/branches supported by the portal | JSON |
| `data/colleges.json` | Supported college list and campus metadata | JSON |

### Practice Questions, Scenarios & Study Content (JSON & Markdown)
| File | Purpose | Format |
|---|---|---|
| `data/aptitude_questions.json` | Aptitude practice questions and answers | JSON |
| `data/aptitude_question_bank.json` | Extended aptitude question bank by topic | JSON |
| `data/interview_questions.json` | Technical, HR, and behavioral interview question bank | JSON |
| `data/group_discussion_topics.json` | Group Discussion (GD) practice prompts and key points | JSON |
| `data/gd_topics_catalog.json` | Categorized catalog of GD topics | JSON |
| `data/dsa_topics.json` | Data Structures & Algorithms checklist topics | JSON |
| `data/dsa_pattern_cues.json` | Problem-solving pattern cues for DSA practice | JSON |
| `data/core_cs_flashcards.json` | Core CS (OS, DBMS, CN, OOP) revision flashcards | JSON |
| `data/learning_resources.json` | Curated study links and learning materials | JSON |
| `data/concurreny_scenarios.json` | Concurrency & multithreading practice scenarios | JSON |
| `data/edge_case_catalog.json` | Common coding edge-case checklists | JSON |
| `data/git_workflow_scenarios.json` | Git branching and workflow practice scenarios | JSON |
| `data/http_api_scenarios.json` | HTTP & REST API debugging scenarios | JSON |
| `data/linux_cli_scenarios.json` | Linux command-line practice scenarios | JSON |
| `data/oop_design_patterns.json` | Object-oriented design pattern reference | JSON |
| `data/output_prediction_questions.json` | Code output prediction practice questions | JSON |
| `data/situational_judgement_scenarios.json` | Workplace situational judgement scenarios | JSON |
| `data/sql_index_scenarios.json` | SQL indexing and query optimization scenarios | JSON |
| `data/sql_interview_challenges.json` | SQL interview query challenges | JSON |
| `data/system_design_prompts.json` | System design interview prompts | JSON |
| `data/formula_sheets/*.md` | Printable aptitude and DSA cheat sheets (Markdown) | Markdown |

### Resume, Offer, Checklists & FAQ Knowledge Base Data (JSON)
| File | Purpose | Format |
|---|---|---|
| `data/skill_aliases.json` | Equivalent skill names (e.g., `JS` and `JavaScript`) | JSON |
| `data/skill_certifications.json` | Recommended certifications mapped to skills | JSON |
| `data/certification_contribution_template.json` | Template for adding new certification entries | JSON |
| `data/skill_verification_quizzes.json` | Short quizzes to verify listed resume skills | JSON |
| `data/tech_canonical_names.json` | Standard capitalization/spelling for technology names | JSON |
| `data/resume_action_verbs.json` | Strong action verbs for resume bullet suggestions | JSON |
| `data/answer_benchmarks.json` | Sample benchmark answers for interview evaluation | JSON |
| `data/offer_clause_guide.json` | Plain-language explanations of job offer clauses | JSON |
| `data/offer_clause_rules.json` | Rules for flagging unusual offer letter clauses | JSON |
| `data/salary_calculator_assumptions.json` | CTC-to-in-hand salary breakdown assumptions | JSON |
| `data/outreach_templates.json` | Recruiter outreach message templates | JSON |
| `data/followup_emails_templates.json` | Post-interview follow-up email templates | JSON |
| `data/placement_glossary.json` | Glossary of campus placement terms for students | JSON |
| `data/achievement_badges.json` | Student milestone badges and criteria | JSON |
| `data/changelog.json` | Release notes shown in the app | JSON |
| `data/ai_eval_dataset.json` | Sample evaluation dataset for prompt quality checks | JSON |
| `data/data_dictionary_annotations.json` | Descriptions for generated data dictionary | JSON |
| `data/schemas/*.schema.json` | Validation schemas ensuring edited JSON files stay valid | JSON |

> **Tip:** If your deployment adds Markdown FAQ documents under `data/knowledge_base/*.md` or checklist JSON files (such as `data/online_interview_checklist.json`), those are also plain Markdown/JSON files you can edit directly.

---

## 4. Maintenance: Updates, Backups & Student Privacy

### Updating Data Safely
- Always make a copy of any JSON file before editing it.
- Keep quotation marks `"` and commas `,` intact in `.json` files.
- Run the built-in validation scripts (`python scripts/validate_company_data.py`, `python scripts/validate_achievement_badges.py`) or `python utils/deployment_check.py` after edits.

### Backups
- **SQLite deployments:** Periodically copy `placement_agent.db` (and your customized `data/` folder) to a secure backup location or use the `backups/` directory (`utils/backup_restoration.py`).
- **PostgreSQL deployments:** Schedule regular `pg_dump` backups before upgrading the app.

### Answering Student Privacy Questions
Students often ask what happens to their uploaded resumes. Placement cells can share these facts:
1. **Personal contact details are redacted before AI calls:** When `ENABLE_PII_REDACTION=true` (the default), emails, phone numbers, and street addresses are scrubbed before text is sent to Gemini.
2. **Temporary uploads are deleted:** Uploaded PDF/DOCX files are cleaned up after text extraction.
3. **Optional local-only AI:** Switching `AI_PROVIDER=ollama` keeps all AI processing on your college's own server; setting `AI_PROVIDER=none` disables external AI completely.
4. **Demo mode requires no upload:** Students who just want to explore the app can click **Try with a sample resume** without uploading any personal file.
