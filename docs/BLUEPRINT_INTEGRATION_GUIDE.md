# Modular Flask Blueprint Integration & Architecture Guide

> **Architecture Principle:** Every feature in the **AI Campus Placement Agent** is engineered as a **100% self-contained, plug-and-play module** composed exclusively of newly created files (`blueprints/`, `utils/`, `data/`, `templates/`, `static/js/`, `tests/`). Integrating or removing any module requires only registering or unregistering its `Blueprint` in the host Flask application—with zero edits to core route files or shared database schemas.

---

## 1. Complete Directory Layout Map

```text
ai-campus-placement-agent/
├── app.py                                   # Host Flask application entrypoint
├── config.py                                # Central Config (SECRET_KEY, DATABASE_PATH)
├── requirements.txt                         # Python dependencies (Flask, pytest, etc.)
│
├── blueprints/                              # Standalone Flask Blueprints (Presentation + REST APIs)
│   ├── aptitude_drill.py                    # GET /aptitude-drill, POST /api/aptitude-drill/grade
│   ├── capacity_estimator.py                # GET /capacity-estimator, POST /api/capacity-estimator/*
│   ├── concurrency_lab.py                   # GET /concurrency-lab, POST /api/concurrency-lab/grade
│   ├── design_patterns.py                   # GET /design-patterns, POST /api/design-patterns/quiz/grade
│   ├── drive_notice.py                      # GET /drive-notice, POST /api/drive-notice/format
│   ├── followup_composer.py                 # GET /followup-composer, POST /api/followup-composer/compose
│   ├── github_auditor.py                    # GET /github-auditor, POST /api/github-auditor/audit
│   ├── linux_cli_drill.py                   # GET /linux-cli-drill, POST /api/linux-drill/evaluate
│   ├── mock_rubric.py                       # GET /mock-rubric, CRUD /api/mock-rubric/scorecards
│   ├── offer_auditor.py                     # GET /offer-auditor, POST /api/offer-auditor/audit
│   ├── onboarding_roadmap.py                # GET /onboarding-roadmap, CRUD /api/onboarding-roadmap/*
│   ├── sql_index_lab.py                     # GET /sql-index-lab, POST /api/sql-index-lab/analyze
│   └── study_planner.py                     # GET /study-planner, CRUD /api/study-planner/*
│
├── utils/                                   # Deterministic Engines, Analyzers & SQLite Stores
│   ├── aptitude_drill_engine.py             # Timed OA quantitative/logical grader & shortcut steps
│   ├── capacity_estimator_engine.py         # QPS, bandwidth, 5-yr storage & 80/20 cache RAM math
│   ├── concurrency_lab_engine.py            # Race condition, deadlock & starvation diagnostic grader
│   ├── design_patterns_engine.py            # GoF pattern catalog filter & LLD refactoring quiz grader
│   ├── drive_notice_engine.py               # Multi-channel WhatsApp/Telegram & email formatter
│   ├── followup_composer_engine.py          # Tone-calibrated post-interview email interpolator
│   ├── github_auditor_engine.py             # README.md readiness scorer & skeleton generator
│   ├── linux_cli_engine.py                  # Linux shell command normalizer, flag breakdown & safety guard
│   ├── mock_rubric_store.py                 # SQLite `mock_interview_scorecards` store & weighted scorer
│   ├── offer_auditor_engine.py              # Indian campus/startup offer clause scanner & disclaimer
│   ├── onboarding_roadmap_store.py          # SQLite `onboarding_milestones` 30/60/90-day store
│   ├── sql_index_engine.py                  # Isolated `:memory:` SQLite EXPLAIN QUERY PLAN analyzer
│   └── study_planner_engine.py              # SQLite `weekly_study_blocks` allocator & .ics/.md exporter
│
├── data/                                    # Curated Static JSON Rulebooks & Scenario Datasets
│   ├── aptitude_question_bank.json          # Quantitative & logical OA questions + shortcut steps
│   ├── concurrency_scenarios.json           # Multi-threaded Python/Java bugs & thread-safe fixes
│   ├── followup_email_templates.json        # 24h thank-you, 7d check-in & deadline extension templates
│   ├── linux_cli_scenarios.json             # Production troubleshooting drills & flag definitions
│   ├── offer_clause_rules.json              # Service bond, notice period, variable pay & IP rules
│   ├── oop_design_patterns.json             # Before (smell) vs. After (clean) Python/Java catalog
│   └── sql_index_scenarios.json             # Slow-query schemas, seed configs & canonical indexes
│
├── templates/                               # Accessible Bootstrap 5 Jinja2 Templates
│   ├── aptitude_drill.html
│   ├── capacity_estimator.html
│   ├── concurrency_lab.html
│   ├── design_patterns.html
│   ├── drive_notice.html
│   ├── followup_composer.html
│   ├── github_auditor.html
│   ├── linux_cli_drill.html
│   ├── mock_rubric.html
│   ├── offer_auditor.html
│   ├── onboarding_roadmap.html
│   ├── sql_index_lab.html
│   └── study_planner.html
│
├── static/
│   ├── css/
│   │   └── style.css                        # Shared stylesheet referenced by all templates
│   └── js/                                  # Modular Vanilla ES6+ Client Controllers
│       ├── aptitude_drill.js
│       ├── capacity_estimator.js
│       ├── concurrency_lab.js
│       ├── design_patterns.js
│       ├── drive_notice.js
│       ├── followup_composer.js
│       ├── github_auditor.js
│       ├── linux_cli_drill.js
│       ├── mock_rubric.js
│       ├── offer_auditor.js
│       ├── onboarding_roadmap.js
│       ├── sql_index_lab.js
│       └── study_planner.js
│
├── docs/                                    # Standalone Architectural & Operational Documentation
│   ├── API_ENDPOINTS_REFERENCE.md
│   ├── BLUEPRINT_INTEGRATION_GUIDE.md
│   ├── CAMPUS_DEPLOYMENT_PLAYBOOK.md
│   ├── CONTRIBUTING_AND_TESTING.md
│   └── SECURITY_AND_SANDBOX_MODEL.md
│
└── tests/                                   # Hermetic Pytest Unit & Blueprint Route Suites
    ├── test_aptitude_drill.py
    ├── test_capacity_estimator.py
    ├── test_concurrency_lab.py
    ├── test_design_patterns.py
    ├── test_drive_notice.py
    ├── test_followup_composer.py
    ├── test_github_auditor.py
    ├── test_linux_cli_drill.py
    ├── test_mock_rubric.py
    ├── test_offer_auditor.py
    ├── test_onboarding_roadmap.py
    ├── test_sql_index_lab.py
    └── test_study_planner.py
