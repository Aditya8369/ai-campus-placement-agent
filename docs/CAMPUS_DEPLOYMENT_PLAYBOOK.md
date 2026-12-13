# Campus Placement Lifecycle & Deployment Playbook

> **Audience:** Final-Year Engineering Candidates, Student Placement Coordinators, and Training & Placement (T&P) Cells  
> **Architecture:** Modular, self-contained Flask Blueprints (`/blueprints`), deterministic engines (`/utils`), curated datasets (`/data`), and persistent SQLite stores.

---

## Executive Overview

Campus recruitment moves through four predictable operational stages—from pre-placement profile auditing and weekly study time-boxing to Online Assessments (OAs), live technical/system-design interviews, Group Discussions (GDs), post-interview follow-ups, CTC/offer-letter verification, and first-90-days onboarding.

This playbook maps each standalone module of the **AI Campus Placement Agent** to its exact chronological phase, step-by-step student and coordinator workflows, and exportable deliverables (`.md`, `.csv`, `.json`, `.ics`).

### End-to-End Lifecycle Map

| Lifecycle Phase | Primary Objective | Active Blueprint Modules | Exportable Artifacts |
| :--- | :--- | :--- | :--- |
| **Phase 1: Pre-Placement Readiness** | Resume lexical hygiene, eligibility screening, study scheduling, and drive notifications | `/keyword-density`, `/eligibility-checker`, `/study-planner`, `/drive-notice` | `.md` Resume Audit, `.json` Eligibility Report, `.ics` / `.md` Study Plan, WhatsApp & Email Notices |
| **Phase 2: Online Assessments & Technical Rounds** | OA boundary dry-runs, REST/HTTP, Git, Linux CLI, OOP/SOLID, Concurrency, and Capacity Sizing | `/edge-case-lab`, `/http-api-drill`, `/git-simulator`, `/linux-cli-drill`, `/design-patterns`, `/concurrency-lab`, `/capacity-estimator` | `.md` OA Edge-Case Checklist, `.md` Capacity Sizing Sheet |
| **Phase 3: Group Discussions & Behavioral Interviews** | 2-minute GD pitches, 6-slide hackathon/case decks, interview archive logging, and thank-you notes | `/gd-prep`, `/hackathon-deck`, `/interview-experiences`, `/followup-composer` | `.md` 2-Min GD Brief, `.md` 6-Slide Script, `.md`/`.json` Drive Archive, Ready-to-Send Emails |
| **Phase 4: Offer Evaluation & Onboarding** | Indian CTC-to-take-home breakdown, offer-letter clause checks, and 90-day PPO/FTE execution | `/ctc-calculator`, `/offer-auditor`, `/onboarding-roadmap` | `.md`/`.csv` Salary Annexure, `.md` HR Clarification Checklist, `.md` 1:1 Brag-Doc |

---

## Phase 1: Pre-Placement Readiness (6–12 Weeks Before Day-0 Drives)

### Goals
1. Eliminate resume keyword stuffing, buried technical skills, and missing section headers before T&P portal freezes.
2. Benchmark student CGPA, 10th/12th percentages, active backlogs, and branch eligibility against incoming recruiter cutoffs.
3. Lock in a sustainable weekly study schedule balanced alongside final-year coursework and capstone deliverables.
4. Standardize multi-channel placement drive announcements across WhatsApp, Telegram, and institutional email.

### Student Workflow

#### Step 1.1 — Audit Resume Lexical Balance & Section Placement (`/keyword-density`)
1. Open `/keyword-density` and paste the plain-text export of your single-page technical resume.
2. Click **Audit Keyword Density & Sections** to verify:
   - **Standard Section Headers:** Confirms presence and page position of `Education`, `Technical Skills`, `Experience / Internships`, `Projects`, and `Achievements / Leadership`.
   - **Skill Surface Position:** Flags core languages/frameworks (e.g., `Python`, `FastAPI`, `React`, `SQL`, `Docker`) if they first appear in the bottom third (`> 68%` down the page).
   - **Over-Repeated Buzzwords:** Identifies non-technical verbs or adjectives repeated `>= 4` times (`>= 2.4%` density) so you can replace them with quantified impact verbs.
3. Download `resume_keyword_density_audit.md` via **Export Audit Report (.md)** and revise your resume before uploading to the placement portal.

#### Step 1.2 — Screen Academic Eligibility & Shortfall Gaps (`/eligibility-checker`)
1. Navigate to `/eligibility-checker` and enter your **Branch** (`CSE`, `IT`, `AI_DS`, `ECE`, `EE`, `MECH`), **Current CGPA**, **10th %**, **12th / Diploma %**, and **Active Backlogs**.
2. Click **Check Drives** to inspect:
   - **Eligible Drives:** Highlighted with exact CGPA headroom margins (e.g., `+0.35 CGPA margin`).
   - **Shortfall / Ineligible Drives:** Displays exact numeric gaps (e.g., `0.15 CGPA short (need 8.00, have 7.85)`) so you know which upcoming semester targets unlock higher CTC tiers.
3. Use **+ Add Drive Rule** to input newly announced campus recruiter cutoffs and export `campus_eligibility_report.json` for personal tracking.

#### Step 1.3 — Allocate Focused Weekly Study Blocks (`/study-planner`)
1. Open `/study-planner` and configure realistic **Weekday Hours/Day** (e.g., `2.0` hrs starting at `18:00`) and **Weekend Hours/Day** (e.g., `4.0` hrs starting at `10:00`).
2. Select a focused block duration (`45`, `60`, `75`, or `90` minutes) and adjust track weights (`DSA 45%`, `Core CS 25%`, `Aptitude 15%`, `Mock / STAR 15%`).
3. Click **Generate Timetable** to persist your weekly schedule in SQLite (`weekly_study_blocks`), check off completed blocks daily, and click **Export Calendar (.ics)** to import recurring 4-week reminders into Google Calendar or Outlook.

### Placement Coordinator Workflow

#### Step 1.4 — Broadcast Standardized Drive Notices (`/drive-notice`)
1. Open `/drive-notice` whenever a recruiter confirms a drive date.
2. Enter **Company Name**, **Role / Designation**, **Engagement Type** (`Full-Time Placement (FTE)`, `Internship + PPO`, etc.), **CTC / Stipend**, **Eligibility Criteria**, **Selection Rounds**, **Registration Link**, and **Strict Deadline**.
3. Click **Generate Broadcast & Email Notices** to produce:
   - A `*bold*`-formatted **WhatsApp / Telegram Broadcast** message ready for student batch groups.
   - A structured **Formal Institutional Email Notice** with subject line and T&P Cell sign-off.
   - A downloadable `<Company>_Drive_Notice.md` archive bundle.

---

## Phase 2: Online Assessments & Technical Rounds (Weeks 1–8 of Drive Season)

### Goals
1. Prevent hidden Online Assessment (OA) test-case failures on boundary inputs and integer overflows.
2. Build rapid recall for backend, systems, and open-source engineering interviews (HTTP/REST semantics, Git DAG workflows, Linux incident troubleshooting, OOP/SOLID refactoring, Concurrency, and System Design estimation).

### Technical Preparation Workflow

#### Step 2.1 — Pre-Submit OA Boundary Dry-Runs (`/edge-case-lab`)
1. Before submitting solutions during practice OAs, open `/edge-case-lab` and select the problem's domain (`Arrays`, `Strings`, `Linked Lists`, `Trees`, `Graphs`, `Dynamic Programming`, or `Binary Search`).
2. Toggle active constraints (**Empty / Single-Element**, **Negative Values**, **Duplicates / Cycles**, **32-Bit Overflow & `N = 10^5` Scale**).
3. Tick off each pre-submit pitfall rule and use **Copy Input** or **Copy All Test Vectors** to run local dry-runs against edge cases (`[]`, `[-42]`, all-negative arrays, skewed trees, disconnected cycles, 2-element binary search bounds).

#### Step 2.2 — Core Backend & Systems Scenario Drills
Rotate 30–45 minute scenario drills across these five standalone workbenches:
- **REST API & HTTP Semantics (`/http-api-drill`):** Practice diagnosing `401` vs. `403`, idempotent `PUT` vs. partial `PATCH`, `409`/`412` optimistic locking vs. `422` validation errors, `429` + `Retry-After`, `502` vs. `504` gateway timeouts, and `ETag` / `304 Not Modified` caching with **RFC 9110 / RFC 9111** citations.
- **Git & Open-Source Workflows (`/git-simulator`):** Practice `git reset --soft HEAD~1`, `git revert`, `git rebase upstream/main`, `git cherry-pick`, `git stash`, and `git bisect` while inspecting before/after commit DAG graphs and avoiding destructive `--force` / `--hard` pitfalls.
- **Linux Production Debugging (`/linux-cli-drill`):** Troubleshoot port conflicts (`ss -tulpn`), error log filtering (`grep -inE`), full disks (`df -h`), CPU spikes (`ps aux --sort=-%cpu`), SSH key permissions (`chmod 600`), and `awk` log aggregation with flag-by-flag breakdowns.
- **OOP Design Patterns & SOLID (`/design-patterns`):** Compare **Before (Code Smell)** vs. **After (Clean Pattern)** implementations in **Python 3** and **Java 17+** across `Strategy`, `Factory Method`, `Observer`, `Decorator`, `Adapter`, and `Thread-Safe Singleton`, then complete the 5-scenario LLD refactoring drill.
- **Concurrency, Threading & Deadlocks (`/concurrency-lab`):** Diagnose check-then-act race conditions, AB–BA lock-ordering deadlocks, unfair reader-writer starvation, condition-variable spurious wakeups, and bounded thread-pool deadlocks with step-by-step Python/Java fixes.

#### Step 2.3 — System Design Back-of-the-Envelope Sizing (`/capacity-estimator`)
1. For product-company system design rounds, open `/capacity-estimator` and load a preset (*URL Shortener*, *Social Media Feed*) or enter custom **DAU (Millions)**, **Writes/User/Day**, **Read:Write Ratio**, **Peak Multiplier**, and **Replication Factor**.
2. Review **Average & Peak QPS**, **Ingress/Egress Bandwidth**, **5-Year Replicated Storage**, and **80/20 Cache RAM Sizing** alongside the canonical latency table (`L1 Cache ~1ns`, `RAM ~100ns`, `Redis ~0.5–1ms`, `NVMe SSD ~150µs`, `Cross-Region RTT ~100–150ms`), and export `<System>_Capacity_Estimate.md`.

---

## Phase 3: Group Discussions & Behavioral Interviews (Active Elimination Rounds)

### Goals
1. Deliver structured, data-backed 2-minute Group Discussion openings and diplomatic rebuttals without rambling.
2. Pitch hackathon prototypes and corporate case-study solutions within strict 3-, 5-, or 7-minute time limits.
3. Capture round-by-round interview questions immediately after each drive and send timely, tone-calibrated follow-up emails.

### Workflow

#### Step 3.1 — Structure 2-Minute GD Briefs & Rehearse with the Pitch Timer (`/gd-prep`)
1. Open `/gd-prep`, filter by topic category (*Technology & AI Disruption*, *Workplace Culture & IT Policy*, *Economy, Fintech & Public Policy*), and select your stance (`For`, `Against`, or `Balanced / Moderator Synthesis`).
2. Review the timed 4-part structure:
   - **0:00 – 0:20:** Opening Hook
   - **0:20 – 1:15:** Data-Backed Talking Points & Real-World Statistics
   - **1:15 – 1:35:** Diplomatic Rebuttal Entry Phrases
   - **1:35 – 2:00:** Closing Synthesis
3. Click **Start** on the **2-Min Pitch Timer (`02:00`)** to rehearse aloud and export `<topic_id>_GD_Brief.md`.

#### Step 3.2 — Build 6-Slide Hackathon & Case-Study Pitch Scripts (`/hackathon-deck`)
1. For hackathon hiring challenges or corporate case finals, open `/hackathon-deck`, enter your solution title, problem statement, architecture flow, tech stack, and measurable impact, and select `3-Minute`, `5-Minute`, or `7-Minute` duration budgets.
2. Click **Generate 6-Slide Outline & Scripts** to get word-budgeted speaker scripts across all 6 slides plus anticipated judge Q&A defense angles, then click **Download Slide Script (.md)**.

#### Step 3.3 — Log Interview Experiences & Send Follow-Up Emails (`/interview-experiences`, `/followup-composer`)
1. **Within 2 hours of finishing an interview:** Open `/interview-experiences` and record the company, role, difficulty, verdict (`Selected`, `Waitlisted`, `Not Selected`), round-by-round breakdown, and exact questions asked so juniors and batchmates can filter the shared archive or export `campus_interview_experiences.md`.
2. **Within 12–24 hours of the round:** Open `/followup-composer`, choose **24-Hour Post-Interview Thank-You Email** (or **7-Day Recruiter Status Check-In** / **Polite Offer Deadline Extension**), customize the technical discussion highlight, and copy the subject and body to your email client.

---

## Phase 4: Offer Evaluation & Onboarding (Post-Selection to Day 90)

### Goals
1. Compare competing job offers transparently based on monthly post-deduction take-home pay rather than headline CTC alone.
2. Identify restrictive contract clauses (service bonds, 90-day notice periods, variable-pay clawbacks, blanket IP assignment) and clarify them with HR before signing.
3. Execute a structured 90-day internship or new-grad onboarding plan to maximize Pre-Placement Offer (PPO) conversion and early career impact.

### Workflow

#### Step 4.1 — Estimate Monthly In-Hand Salary from Headline CTC (`/ctc-calculator`)
1. Open `/ctc-calculator` and input the offer's **Headline CTC (LPA)**, **One-Time Joining Bonus (LPA)**, **Variable Bonus %**, **Basic %**, **EPF Rule** (`12% of Basic` vs. `₹1,800/mo` statutory ceiling), and **Monthly Professional Tax**.
2. Click **Calculate Take-Home Breakdown** to separate **Fixed Annual Gross**, **Employer PF**, **Notional Gratuity (4.81%)**, and the **New-Regime ₹75,000 Standard Deduction**, comparing **Monthly Pre-Tax Fixed** vs. **Estimated Monthly In-Hand** (noting the explicit educational-estimate disclaimer).
3. Export `ctc_salary_breakdown.csv` or `ctc_salary_breakdown.md` to compare multiple offers side-by-side.

#### Step 4.2 — Scan Offer Letter Clauses & Prepare HR Questions (`/offer-auditor`)
1. Open `/offer-auditor` and paste the compensation, service bond, notice period, probation, variable bonus, and intellectual property sections from your offer letter.
2. Click **Scan Clauses & Generate HR Questions** to inspect extracted bond amounts/durations, notice-period days, caution index (`0–100`), and prioritized questions to ask HR politely before signing, then download `offer_letter_clause_audit.md`.

#### Step 4.3 — Execute First-90-Days Onboarding & Compile 1:1 Brag-Doc (`/onboarding-roadmap`)
1. On Day 1 of your internship or full-time role, open `/onboarding-roadmap` to track pre-seeded milestones across:
   - **Days 1–30 (Setup & Codebase):** Dev environment setup, service architecture mapping, first merged starter PR, and 30-day manager alignment.
   - **Days 31–60 (Feature Ownership):** End-to-end feature ownership, automated test coverage, PR reviews, and on-call shadowing.
   - **Days 61–90 (Impact & PPO Review):** Benchmarked latency/reliability improvements, team runbook updates, and PPO/FTE conversion demo.
2. Add team-specific goals, log PR numbers and metrics in each milestone's **1:1 Brag-Doc Evidence** field, and click **Export 1:1 Brag-Doc (.md)** ahead of your mid-point and final manager reviews.

---

## Quick Verification Checklist for T&P Administrators

Before launching the portal for a new graduating batch:
- [ ] Verify all standalone Blueprints are registered in the Flask application (`eligibility_checker_bp`, `ctc_calculator_bp`, `http_api_drill_bp`, `git_simulator_bp`, `gd_prep_bp`, `interview_experiences_bp`, `edge_case_lab_bp`, `hackathon_deck_bp`, `keyword_density_bp`, `followup_composer_bp`, `linux_cli_drill_bp`, `design_patterns_bp`, `drive_notice_bp`, `study_planner_bp`, `concurrency_lab_bp`, `onboarding_roadmap_bp`, `capacity_estimator_bp`, `offer_auditor_bp`).
- [ ] Run the full automated `pytest` suite (`pytest -v`) to confirm SQLite table initialization, JSON dataset loading, and export endpoints pass cleanly.
- [ ] Seed current-season campus drive eligibility rules in `/eligibility-checker` and share the portal URL during the pre-placement orientation session.