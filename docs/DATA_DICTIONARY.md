# Database Data Dictionary

> **Auto-generated from database migrations, service schemas, runtime upgraders, and [data/data_dictionary_annotations.json](../data/data_dictionary_annotations.json).**  
> Regenerate after any schema change with `python scripts/generate_data_dictionary.py` or verify freshness in CI via `python scripts/generate_data_dictionary.py --check`.

## Overview

- **Total Tables**: 195
- **Total Columns**: 1892
- **Foreign Keys**: 13
- **Database Indexes**: 458 (249 explicit DDL indexes + unique/PK constraint indexes)
- **Sensitive / Personal Data Columns Marked (`PII`)**: 347 across 174 tables
- **Total Columns**: 1883
- **Foreign Keys**: 13
- **Database Indexes**: 456 (247 explicit DDL indexes + unique/PK constraint indexes)
- **Total Tables**: 196
- **Total Columns**: 1900
- **Foreign Keys**: 13
- **Database Indexes**: 460 (249 explicit DDL indexes + unique/PK constraint indexes)
- **Total Columns**: 1886
- **Foreign Keys**: 13
- **Database Indexes**: 460 (248 explicit DDL indexes + unique/PK constraint indexes)
- **Sensitive / Personal Data Columns Marked (`PII`)**: 348 across 175 tables
- **Total Tables**: 198
- **Total Columns**: 1921
- **Foreign Keys**: 14
- **Database Indexes**: 467 (253 explicit DDL indexes + unique/PK constraint indexes)
- **Sensitive / Personal Data Columns Marked (`PII`)**: 349 across 177 tables
- **Total Tables**: 195
- **Total Columns**: 1892
- **Foreign Keys**: 13
- **Database Indexes**: 458 (249 explicit DDL indexes + unique/PK constraint indexes)
- **Sensitive / Personal Data Columns Marked (`PII`)**: 347 across 174 tables
- **Total Columns**: 1894
- **Foreign Keys**: 13
- **Database Indexes**: 457 (248 explicit DDL indexes + unique/PK constraint indexes)
- **Sensitive / Personal Data Columns Marked (`PII`)**: 347 across 174 tables
- **Total Columns**: 1892
- **Foreign Keys**: 13
- **Database Indexes**: 457 (248 explicit DDL indexes + unique/PK constraint indexes)
- **Sensitive / Personal Data Columns Marked (`PII`)**: 346 across 174 tables

## Personal Data Retention & Deletion Paths

Columns marked **Yes** under `Sensitive (PII)` are governed by the following retention and deletion workflows:

| Retention Key | Policy / Path | Enforcement & Code Reference |
|---|---|---|
| [`account_delete`](#personal-data-retention--deletion-paths) | **Account & Cascading Delete** | User-triggered via `/account/delete` (`db/users.py: delete_user_account_and_personal_data`) or automated inactivity purge via `INACTIVE_ACCOUNT_DAYS` (`utils/account_retention_service.py`). |
| [`analysis_delete`](#personal-data-retention--deletion-paths) | **Per-Analysis or Account Delete** | User-triggered deletion per report on `/history` (`DELETE /delete/<analysis_id>`) or cascading account erase via `/account/delete` (`db/users.py: delete_user_account_and_personal_data`). |
| [`catalog_reference`](#personal-data-retention--deletion-paths) | **Shared Non-Personal Reference Data** | Managed by administrators/maintainers; contains no student personal data. |
| [`ephemeral_token`](#personal-data-retention--deletion-paths) | **Short-Lived Token Expiry + Account Delete** | Expires automatically after verification/reset/session TTL and removed on `/account/delete` (`db/users.py`). |
| [`ip_anonymization`](#personal-data-retention--deletion-paths) | **Subnet Truncated + Account Delete** | IPv4 truncated to `/24` and IPv6 to `/48` by `ANONYMIZE_IPS` (`utils/security_activity_service.py`); purged with account deletion via `/account/delete`. |
| [`retention_policy`](#personal-data-retention--deletion-paths) | **Configurable Media/Draft Retention + Account Delete** | Controlled by `utils/data_retention_service.py` (30 days, 90 days, 1 year, or indefinite) and removed on `/account/delete`. |
| [`system_telemetry`](#personal-data-retention--deletion-paths) | **Operational Telemetry (No User PII)** | Stores aggregate or correlation metrics only; periodic log/metric pruning (`PERFORMANCE_RETENTION_DAYS`, `/admin/csp-violations/clear`). |

## Sensitive Columns Index (Privacy Audit)

Quick-reference index of every column marked sensitive (`PII`) for privacy, redaction, and GDPR/retention reviews:

| Table | Column | Type | Sensitivity Category | Retention / Deletion | Meaning |
|---|---|---|---|---|---|
| [`_mig023_ai_analysis_feedback_reports`](#_mig023_ai_analysis_feedback_reports) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`_mig023_ai_analysis_feedback_reports`](#_mig023_ai_analysis_feedback_reports) | `admin_notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`_mig023_app_round_reflections`](#_mig023_app_round_reflections) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`_mig023_app_timeline`](#_mig023_app_timeline) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`_mig023_app_timeline`](#_mig023_app_timeline) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`_mig023_application_rounds`](#_mig023_application_rounds) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`_mig023_interview_answers`](#_mig023_interview_answers) | `answer_text` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`_mig023_interview_session_state`](#_mig023_interview_session_state) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`_mig023_referral_contacts`](#_mig023_referral_contacts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`_mig023_referral_contacts`](#_mig023_referral_contacts) | `name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`_mig023_referral_contacts`](#_mig023_referral_contacts) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`account_recovery_codes`](#account_recovery_codes) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`account_recovery_codes`](#account_recovery_codes) | `code_hash` | `TEXT` | **Credentials** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Cryptographic credential or authentication secret. |
| [`admin_invitation_audit_logs`](#admin_invitation_audit_logs) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`admin_invitation_audit_logs`](#admin_invitation_audit_logs) | `target_email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`admin_invitation_audit_logs`](#admin_invitation_audit_logs) | `ip_address` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`admin_user_audit_logs`](#admin_user_audit_logs) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`admin_user_audit_logs`](#admin_user_audit_logs) | `target_user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`admin_user_audit_logs`](#admin_user_audit_logs) | `target_email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`admin_user_audit_logs`](#admin_user_audit_logs) | `ip_address` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`ai_analysis_feedback_reports`](#ai_analysis_feedback_reports) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`ai_analysis_feedback_reports`](#ai_analysis_feedback_reports) | `admin_notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`ai_quota_audit_logs`](#ai_quota_audit_logs) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`ai_quota_audit_logs`](#ai_quota_audit_logs) | `target_user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`analyses`](#analyses) | `resume_filename` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`analyses`](#analyses) | `results_json` | `TEXT` | **Resume & Career Data** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Structured evaluation JSON including extracted resume text (encrypted when key configured). |
| [`analyses`](#analyses) | `student_id` | `TEXT` | **Account Identifier** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating saved analyses. |
| [`analyses`](#analyses) | `target_role` | `TEXT` | **Academic & Career Profile** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`analyses`](#analyses) | `target_company` | `TEXT` | **Academic & Career Profile** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`analysis_annotations`](#analysis_annotations) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`analysis_cache`](#analysis_cache) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`analysis_hash_cache`](#analysis_hash_cache) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`analysis_records`](#analysis_records) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`analysis_reproducibility_records`](#analysis_reproducibility_records) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`analysis_section_feedback`](#analysis_section_feedback) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`analysis_version_metadata`](#analysis_version_metadata) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`announcement_audit_logs`](#announcement_audit_logs) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`announcement_audit_logs`](#announcement_audit_logs) | `ip_address` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`announcement_dismissals`](#announcement_dismissals) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`announcement_webhook_channels`](#announcement_webhook_channels) | `updated_by` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Administrator identifier that last configured the announcement webhook channel. |
| [`announcements`](#announcements) | `created_by` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`api_retry_records`](#api_retry_records) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`application_deadline_reminders`](#application_deadline_reminders) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`application_error_logs`](#application_error_logs) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`application_offer_decision_notes`](#application_offer_decision_notes) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`application_offer_decision_notes`](#application_offer_decision_notes) | `ctc_lpa` | `REAL` | **Financial / Offer Compensation** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| [`application_offer_decision_notes`](#application_offer_decision_notes) | `culture_and_team_notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`application_offer_decision_notes`](#application_offer_decision_notes) | `hr_contact_info` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Telephone number or direct contact information supplied by user. |
| [`application_round_reflections`](#application_round_reflections) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`application_rounds`](#application_rounds) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`application_stage_history`](#application_stage_history) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`application_stage_history`](#application_stage_history) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`aptitude_attempts`](#aptitude_attempts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`aptitude_attempts`](#aptitude_attempts) | `results_json` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`async_analysis_tasks`](#async_analysis_tasks) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`async_analysis_tasks`](#async_analysis_tasks) | `resume_filename` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`auth_sessions`](#auth_sessions) | `user_id` | `TEXT` | **Account Identifier** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`auth_sessions`](#auth_sessions) | `token_hash` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`auth_sessions`](#auth_sessions) | `client_label` | `TEXT` | **Device Metadata** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Client browser or device metadata. |
| [`batch_comparisons`](#batch_comparisons) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`batch_comparisons`](#batch_comparisons) | `resume_filename` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`batch_comparisons`](#batch_comparisons) | `results_json` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`bookmarked_coding_questions`](#bookmarked_coding_questions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`bookmarked_interview_questions`](#bookmarked_interview_questions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`bookmarked_interview_questions`](#bookmarked_interview_questions) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`bulk_application_action_logs`](#bulk_application_action_logs) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`campus_interview_experiences`](#campus_interview_experiences) | `questions_json` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`career_preferences`](#career_preferences) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`career_preferences`](#career_preferences) | `expected_salary_min` | `REAL` | **Financial / Offer Compensation** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| [`career_preferences`](#career_preferences) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`changelog_user_state`](#changelog_user_state) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`coding_bookmark_folders`](#coding_bookmark_folders) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`coding_bookmark_folders`](#coding_bookmark_folders) | `name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`coding_profile_handles`](#coding_profile_handles) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`coding_profile_handles`](#coding_profile_handles) | `leetcode_username` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`coding_profile_handles`](#coding_profile_handles) | `codeforces_username` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`coding_spaced_repetition`](#coding_spaced_repetition) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`coding_submissions`](#coding_submissions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`coding_submissions`](#coding_submissions) | `code` | `TEXT` | **Resume & Career Content** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`coding_submissions`](#coding_submissions) | `test_results_json` | `TEXT` | **Resume & Career Content** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`cohort_benchmarks`](#cohort_benchmarks) | `department` | `TEXT` | **Academic & Career Profile** | [Shared Non-Personal Reference Data](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`cohort_benchmarks`](#cohort_benchmarks) | `grad_year` | `INTEGER` | **Academic & Career Profile** | [Shared Non-Personal Reference Data](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`cohort_benchmarks`](#cohort_benchmarks) | `target_company` | `TEXT` | **Academic & Career Profile** | [Shared Non-Personal Reference Data](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`company_eligibility_rules`](#company_eligibility_rules) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`company_eligibility_rules`](#company_eligibility_rules) | `max_active_backlogs` | `INTEGER` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`company_import_audit_logs`](#company_import_audit_logs) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`company_import_audit_logs`](#company_import_audit_logs) | `ip_address` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`company_ppt_notes`](#company_ppt_notes) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`company_ppt_notes`](#company_ppt_notes) | `target_role` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`company_preparation_checklists`](#company_preparation_checklists) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`company_profile_suggestions`](#company_profile_suggestions) | `website_url` | `TEXT` | **Social / Portfolio Link** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| [`company_profile_suggestions`](#company_profile_suggestions) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`company_profile_suggestions`](#company_profile_suggestions) | `submitter_email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`company_profile_suggestions`](#company_profile_suggestions) | `moderator_notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`company_profiles`](#company_profiles) | `website_url` | `TEXT` | **Social / Portfolio Link** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| [`company_profiles`](#company_profiles) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`cs_flashcard_progress`](#cs_flashcard_progress) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`custom_question_packs`](#custom_question_packs) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`custom_question_packs`](#custom_question_packs) | `questions_json` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`custom_topic_practice_sessions`](#custom_topic_practice_sessions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`daily_placement_prep_tasks`](#daily_placement_prep_tasks) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`daily_prep_checkins`](#daily_prep_checkins) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`daily_question_submissions`](#daily_question_submissions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`daily_user_ai_usage`](#daily_user_ai_usage) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`demo_accounts`](#demo_accounts) | `full_name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`demo_accounts`](#demo_accounts) | `email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`demo_accounts`](#demo_accounts) | `graduation_year` | `INTEGER` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`deprecated_api_metrics`](#deprecated_api_metrics) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`deprecated_api_metrics`](#deprecated_api_metrics) | `client_ip` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`deprecated_api_metrics`](#deprecated_api_metrics) | `user_agent` | `TEXT` | **Device Metadata** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Client browser or device metadata. |
| [`drive_day_checklists`](#drive_day_checklists) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`drive_logistics_plans`](#drive_logistics_plans) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`drive_logistics_plans`](#drive_logistics_plans) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`dsa_topic_progress`](#dsa_topic_progress) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`email_notification_preferences`](#email_notification_preferences) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`email_notification_preferences`](#email_notification_preferences) | `email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`email_verification_tokens`](#email_verification_tokens) | `user_id` | `TEXT` | **Account Identifier** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`email_verification_tokens`](#email_verification_tokens) | `token_hash` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`email_writing_attempts`](#email_writing_attempts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating saved email writing attempts. |
| [`experience_moderation_logs`](#experience_moderation_logs) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`explanation_feedback`](#explanation_feedback) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`extempore_attempts`](#extempore_attempts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating extempore speaking attempts. |
| [`extempore_attempts`](#extempore_attempts) | `transcript` | `TEXT` | **Resume & Career Content** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`faculty_interventions`](#faculty_interventions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`faculty_interventions`](#faculty_interventions) | `student_name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`faculty_interventions`](#faculty_interventions) | `student_email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`faculty_interventions`](#faculty_interventions) | `department` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`faculty_interventions`](#faculty_interventions) | `graduation_year` | `INTEGER` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`faculty_interventions`](#faculty_interventions) | `suggested_action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`faculty_interventions`](#faculty_interventions) | `action_notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`failed_login_attempts`](#failed_login_attempts) | `ip_address` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`feature_flag_audit_logs`](#feature_flag_audit_logs) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`feature_flag_audit_logs`](#feature_flag_audit_logs) | `ip_address` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`gd_practice_attempts`](#gd_practice_attempts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`hackathon_achievements`](#hackathon_achievements) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating hackathon and contest entries. |
| [`hackathon_achievements`](#hackathon_achievements) | `result` | `TEXT` | **Resume & Career Content** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`in_app_notifications`](#in_app_notifications) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`inactive_account_warnings`](#inactive_account_warnings) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`interview_answers`](#interview_answers) | `answer_text` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`interview_communication_feedback`](#interview_communication_feedback) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`interview_communication_feedback`](#interview_communication_feedback) | `answer_text` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`interview_experience_helpful_votes`](#interview_experience_helpful_votes) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`interview_experiences`](#interview_experiences) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`interview_experiences`](#interview_experiences) | `moderation_notes` | `TEXT` | **Resume & Career Content** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`interview_flashcard_reviews`](#interview_flashcard_reviews) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`interview_flashcards`](#interview_flashcards) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`interview_preparation_notes`](#interview_preparation_notes) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`interview_recovery_sessions`](#interview_recovery_sessions) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`interview_session_state`](#interview_session_state) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`interviews`](#interviews) | `questions_json` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`interviews`](#interviews) | `answers_json` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`job_application_activity_timeline`](#job_application_activity_timeline) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`job_application_activity_timeline`](#job_application_activity_timeline) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`job_application_contacts`](#job_application_contacts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`job_application_contacts`](#job_application_contacts) | `name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`job_application_contacts`](#job_application_contacts) | `email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`job_application_contacts`](#job_application_contacts) | `phone` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Telephone number or direct contact information supplied by user. |
| [`job_application_contacts`](#job_application_contacts) | `linkedin_url` | `TEXT` | **Social / Portfolio Link** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| [`job_application_contacts`](#job_application_contacts) | `notes` | `TEXT` | **Resume & Career Content** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`job_applications`](#job_applications) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`job_applications`](#job_applications) | `notes` | `TEXT` | **Resume & Career Content** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`job_applications`](#job_applications) | `resume_filename` | `TEXT` | **Resume & Career Content** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`job_applications`](#job_applications) | `recruiter_email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`mock_assessment_attempts`](#mock_assessment_attempts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`mock_assessment_attempts`](#mock_assessment_attempts) | `results_json` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`mock_interview_scorecards`](#mock_interview_scorecards) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`multi_role_comparisons`](#multi_role_comparisons) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`multi_role_comparisons`](#multi_role_comparisons) | `resume_snippet` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`multi_role_comparisons`](#multi_role_comparisons) | `comparison_results_json` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`notification_delivery_logs`](#notification_delivery_logs) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`onboarding_milestones`](#onboarding_milestones) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`open_source_checklist_progress`](#open_source_checklist_progress) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`output_prediction_attempts`](#output_prediction_attempts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`password_reset_tokens`](#password_reset_tokens) | `user_id` | `TEXT` | **Account Identifier** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`password_reset_tokens`](#password_reset_tokens) | `token_hash` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`peer_accountability_groups`](#peer_accountability_groups) | `name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`peer_accountability_groups`](#peer_accountability_groups) | `creator_student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`peer_feedback_requests`](#peer_feedback_requests) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`peer_feedback_requests`](#peer_feedback_requests) | `share_token` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`peer_feedback_requests`](#peer_feedback_requests) | `sanitized_transcript` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`peer_feedback_submissions`](#peer_feedback_submissions) | `share_token` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`peer_feedback_submissions`](#peer_feedback_submissions) | `peer_user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`peer_group_goals`](#peer_group_goals) | `created_by_student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`peer_group_member_progress`](#peer_group_member_progress) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`peer_group_members`](#peer_group_members) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`peer_mock_scorecards`](#peer_mock_scorecards) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`pending_email_changes`](#pending_email_changes) | `user_id` | `TEXT` | **Account Identifier** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`pending_email_changes`](#pending_email_changes) | `old_email` | `TEXT` | **Contact Info** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`pending_email_changes`](#pending_email_changes) | `new_email` | `TEXT` | **Contact Info** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`pending_email_changes`](#pending_email_changes) | `token_hash` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`pending_email_changes`](#pending_email_changes) | `cancel_token_hash` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`phone_screening_progress`](#phone_screening_progress) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating phone screening checklist and session state. |
| [`placement_activity_timeline`](#placement_activity_timeline) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`placement_applications`](#placement_applications) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`placement_applications`](#placement_applications) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`placement_document_vault`](#placement_document_vault) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`placement_qa_answers`](#placement_qa_answers) | `author_user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Account ID of the student or senior who answered the placement doubt. |
| [`placement_qa_questions`](#placement_qa_questions) | `author_user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Account ID of the student who asked the placement doubt. |
| [`placement_qa_reports`](#placement_qa_reports) | `reporter_user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Account ID of the student who submitted a moderation report. |
| [`placement_qa_votes`](#placement_qa_votes) | `voter_user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Account ID of the user who cast an upvote (enforces single vote per post). |
| [`preparation_activity_log`](#preparation_activity_log) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`preparation_calendar_events`](#preparation_calendar_events) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`preparation_goals`](#preparation_goals) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`preparation_goals`](#preparation_goals) | `target_role` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`preparation_goals`](#preparation_goals) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`preparation_snapshots`](#preparation_snapshots) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`public_portfolios`](#public_portfolios) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`public_portfolios`](#public_portfolios) | `show_headline` | `INTEGER` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`public_portfolios`](#public_portfolios) | `headline` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`public_portfolios`](#public_portfolios) | `skills_json` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`public_portfolios`](#public_portfolios) | `contact_email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`reading_comfort_preferences`](#reading_comfort_preferences) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`recently_viewed_jobs`](#recently_viewed_jobs) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`recommendation_dismissals`](#recommendation_dismissals) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`recommendation_dismissals`](#recommendation_dismissals) | `custom_notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`recruiter_contacts`](#recruiter_contacts) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`recruiter_contacts`](#recruiter_contacts) | `email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`recruiter_contacts`](#recruiter_contacts) | `phone` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Telephone number or direct contact information supplied by user. |
| [`recruiter_contacts`](#recruiter_contacts) | `linkedin_url` | `TEXT` | **Social / Portfolio Link** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| [`recruiter_contacts`](#recruiter_contacts) | `role_or_department` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`recruiter_contacts`](#recruiter_contacts) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`referral_contacts`](#referral_contacts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`referral_contacts`](#referral_contacts) | `name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`referral_contacts`](#referral_contacts) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`referral_outreach`](#referral_outreach) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`referral_outreach`](#referral_outreach) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`resume_tailoring_checklist_state`](#resume_tailoring_checklist_state) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`resume_upload_fingerprints`](#resume_upload_fingerprints) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`resume_version_custom_labels`](#resume_version_custom_labels) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`resume_version_custom_labels`](#resume_version_custom_labels) | `change_notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`resume_versions`](#resume_versions) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`resume_versions`](#resume_versions) | `target_company` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`resume_versions`](#resume_versions) | `target_role` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`resume_versions`](#resume_versions) | `resume_text` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`resume_versions`](#resume_versions) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`roadmap_task_progress`](#roadmap_task_progress) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`roadmap_task_progress`](#roadmap_task_progress) | `target_role` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`saved_internships`](#saved_internships) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`saved_internships`](#saved_internships) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`saved_job_descriptions`](#saved_job_descriptions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`saved_job_descriptions`](#saved_job_descriptions) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`saved_question_explanations`](#saved_question_explanations) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`saved_scam_checks`](#saved_scam_checks) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`schedule_conflict_acknowledgements`](#schedule_conflict_acknowledgements) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`season_rollover_audit_logs`](#season_rollover_audit_logs) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`season_rollover_audit_logs`](#season_rollover_audit_logs) | `ip_address` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`secure_shared_reports`](#secure_shared_reports) | `token` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`secure_shared_reports`](#secure_shared_reports) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`security_activity_log`](#security_activity_log) | `user_id` | `TEXT` | **Account Identifier** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`security_activity_log`](#security_activity_log) | `ip_masked` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`shared_preparation_plans`](#shared_preparation_plans) | `token` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`shared_preparation_plans`](#shared_preparation_plans) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`shared_preparation_plans`](#shared_preparation_plans) | `mentor_email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`shared_report_views`](#shared_report_views) | `viewer_ip` | `TEXT` | **Network / IP** | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| [`shared_report_views`](#shared_report_views) | `user_agent` | `TEXT` | **Device Metadata** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Client browser or device metadata. |
| [`shared_reports`](#shared_reports) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`skill_quiz_attempts`](#skill_quiz_attempts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`skill_verifications`](#skill_verifications) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`soft_deleted_items`](#soft_deleted_items) | `undo_token` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`soft_deleted_items`](#soft_deleted_items) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`star_stories`](#star_stories) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`star_stories`](#star_stories) | `situation` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`star_stories`](#star_stories) | `task` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`star_stories`](#star_stories) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`star_stories`](#star_stories) | `result` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_achievement_badges`](#student_achievement_badges) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_action_card_dismissals`](#student_action_card_dismissals) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_batch_profiles`](#student_batch_profiles) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_batch_profiles`](#student_batch_profiles) | `graduation_year` | `INTEGER` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_batch_profiles`](#student_batch_profiles) | `department` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_batch_profiles`](#student_batch_profiles) | `cgpa` | `REAL` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_behavioural_stories`](#student_behavioural_stories) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_behavioural_stories`](#student_behavioural_stories) | `situation` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_behavioural_stories`](#student_behavioural_stories) | `task` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_behavioural_stories`](#student_behavioural_stories) | `action` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_behavioural_stories`](#student_behavioural_stories) | `result` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_checklist_settings`](#student_checklist_settings) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_coding_submissions`](#student_coding_submissions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_coding_submissions`](#student_coding_submissions) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_courses`](#student_courses) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating personal course progress records. |
| [`student_courses`](#student_courses) | `notes` | `TEXT` | **Career & Learning Data** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Optional personal study notes added by the student for a tracked course. |
| [`student_deadline_preferences`](#student_deadline_preferences) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_hr_answers`](#student_hr_answers) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_hr_answers`](#student_hr_answers) | `answer_text` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_invitations`](#student_invitations) | `email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`student_invitations`](#student_invitations) | `name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`student_invitations`](#student_invitations) | `graduation_year` | `INTEGER` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_invitations`](#student_invitations) | `token` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`student_invitations`](#student_invitations) | `created_by` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_job_offers`](#student_job_offers) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_job_offers`](#student_job_offers) | `base_salary` | `REAL` | **Financial / Offer Compensation** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| [`student_job_offers`](#student_job_offers) | `bonus` | `REAL` | **Financial / Offer Compensation** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| [`student_job_offers`](#student_job_offers) | `equity_annual` | `REAL` | **Financial / Offer Compensation** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| [`student_job_offers`](#student_job_offers) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_learning_resource_progress`](#student_learning_resource_progress) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_learning_resources`](#student_learning_resources) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_learning_resources`](#student_learning_resources) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_notification_preferences`](#student_notification_preferences) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_outreach_drafts`](#student_outreach_drafts) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_outreach_drafts`](#student_outreach_drafts) | `target_company` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_outreach_drafts`](#student_outreach_drafts) | `target_role` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_outreach_drafts`](#student_outreach_drafts) | `recipient_name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| [`student_profiles`](#student_profiles) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Foreign key linking profile fields to the owning user account. |
| [`student_profiles`](#student_profiles) | `full_name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's full name displayed on profile and exports. |
| [`student_profiles`](#student_profiles) | `email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's profile contact email address. |
| [`student_profiles`](#student_profiles) | `phone` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Optional student telephone number. |
| [`student_profiles`](#student_profiles) | `department` | `TEXT` | **Academic Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's academic branch or department. |
| [`student_profiles`](#student_profiles) | `grad_year` | `INTEGER` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_profiles`](#student_profiles) | `cgpa` | `REAL` | **Academic Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Canonical 10-point CGPA score. |
| [`student_profiles`](#student_profiles) | `backlogs` | `INTEGER` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_profiles`](#student_profiles) | `target_role` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_profiles`](#student_profiles) | `target_company` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_profiles`](#student_profiles) | `skills_json` | `TEXT` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_profiles`](#student_profiles) | `linkedin_url` | `TEXT` | **Social / Portfolio Link** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's LinkedIn profile URL. |
| [`student_profiles`](#student_profiles) | `github_url` | `TEXT` | **Social / Portfolio Link** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's GitHub profile URL. |
| [`student_profiles`](#student_profiles) | `college` | `TEXT` | **Academic Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's college or university name. |
| [`student_profiles`](#student_profiles) | `grade_value` | `REAL` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`student_referral_codes`](#student_referral_codes) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID associated with the personal invite link. |
| [`student_referral_signups`](#student_referral_signups) | `referrer_student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Referrer student ID whose invite link was used for a new signup. |
| [`student_referral_signups`](#student_referral_signups) | `invitee_student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Newly registered account ID used strictly for once-per-account deduplication (never displayed). |
| [`student_resumes`](#student_resumes) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_resumes`](#student_resumes) | `resume_filename` | `TEXT` | **Resume & Career Content** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_setup_checklists`](#student_setup_checklists) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_setup_checklists`](#student_setup_checklists) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`student_streaks`](#student_streaks) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_timezone_settings`](#student_timezone_settings) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_weak_topic_statuses`](#student_weak_topic_statuses) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`student_weak_topic_statuses`](#student_weak_topic_statuses) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`students`](#students) | `cgpa` | `REAL` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`students`](#students) | `active_backlogs` | `INTEGER` | **Academic & Career Profile** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| [`study_sessions`](#study_sessions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`study_sessions`](#study_sessions) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`subject_confidence_history`](#subject_confidence_history) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`subject_confidence_ratings`](#subject_confidence_ratings) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`subject_confidence_ratings`](#subject_confidence_ratings) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`subject_interview_sessions`](#subject_interview_sessions) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`technical_self_assessments`](#technical_self_assessments) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`technical_self_assessments`](#technical_self_assessments) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`terms_acceptances`](#terms_acceptances) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`timed_gd_sessions`](#timed_gd_sessions) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`timed_gd_sessions`](#timed_gd_sessions) | `preparation_notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`unsuitable_question_flags`](#unsuitable_question_flags) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`user_ai_quota_overrides`](#user_ai_quota_overrides) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`user_ai_quota_overrides`](#user_ai_quota_overrides) | `created_by` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`user_calendar_feed_tokens`](#user_calendar_feed_tokens) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`user_calendar_feed_tokens`](#user_calendar_feed_tokens) | `token_hash` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`user_calendar_feed_tokens`](#user_calendar_feed_tokens) | `feed_token` | `TEXT` | **Auth / Verification Token** | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`user_company_watchlist`](#user_company_watchlist) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`user_company_watchlist`](#user_company_watchlist) | `notes` | `TEXT` | **Resume & Career Content** | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`user_feedback`](#user_feedback) | `student_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`user_notification_states`](#user_notification_states) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`user_push_preferences`](#user_push_preferences) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`users`](#users) | `id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Unique internal account identifier. |
| [`users`](#users) | `name` | `TEXT` | **Identity** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display name entered by the user at registration. |
| [`users`](#users) | `email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Verified college or personal email address used for login and alerts. |
| [`users`](#users) | `password_hash` | `TEXT` | **Credentials** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Salted cryptographic password hash (never plaintext). |
| [`users`](#users) | `verification_token` | `TEXT` | **Auth / Verification Token** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| [`users`](#users) | `two_factor_secret` | `TEXT` | **Credentials** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Shared TOTP authenticator secret for 2FA verification. |
| [`users`](#users) | `two_factor_backup_codes` | `TEXT` | **Credentials** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Hashed backup recovery codes JSON. |
| [`users`](#users) | `google_sub` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Google OAuth subject identifier linked after verified email sign-in. |
| [`vocabulary_submissions`](#vocabulary_submissions) | `submitted_by` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`voice_interview_submissions`](#voice_interview_submissions) | `user_id` | `TEXT` | **Account Identifier** | [Configurable Media/Draft Retention + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`voice_interview_submissions`](#voice_interview_submissions) | `raw_transcript` | `TEXT` | **Resume & Career Content** | [Configurable Media/Draft Retention + Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`voice_interview_submissions`](#voice_interview_submissions) | `edited_transcript` | `TEXT` | **Resume & Career Content** | [Configurable Media/Draft Retention + Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| [`web_push_dispatch_log`](#web_push_dispatch_log) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`web_push_subscriptions`](#web_push_subscriptions) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`weekly_email_preferences`](#weekly_email_preferences) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`weekly_email_preferences`](#weekly_email_preferences) | `recipient_email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| [`weekly_prep_goals`](#weekly_prep_goals) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`weekly_study_blocks`](#weekly_study_blocks) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`weekly_summary_logs`](#weekly_summary_logs) | `user_id` | `TEXT` | **Account Identifier** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| [`weekly_summary_logs`](#weekly_summary_logs) | `recipient_email` | `TEXT` | **Contact Info** | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |

## Foreign Keys & Relationships

| Table | Column | References | On Update | On Delete |
|---|---|---|---|---|
| [`_mig023_ai_analysis_feedback_reports`](#_mig023_ai_analysis_feedback_reports) | `analysis_id` | `analyses(id)` | `NO ACTION` | `CASCADE` |
| [`_mig023_app_round_reflections`](#_mig023_app_round_reflections) | `round_id` | `application_rounds(id)` | `NO ACTION` | `CASCADE` |
| [`_mig023_app_round_reflections`](#_mig023_app_round_reflections) | `application_id` | `job_applications(id)` | `NO ACTION` | `CASCADE` |
| [`_mig023_app_timeline`](#_mig023_app_timeline) | `application_id` | `job_applications(id)` | `NO ACTION` | `CASCADE` |
| [`_mig023_application_rounds`](#_mig023_application_rounds) | `application_id` | `job_applications(id)` | `NO ACTION` | `CASCADE` |
| [`_mig023_interview_answers`](#_mig023_interview_answers) | `session_id` | `interviews(id)` | `NO ACTION` | `CASCADE` |
| [`_mig023_interview_session_state`](#_mig023_interview_session_state) | `analysis_id` | `analyses(id)` | `NO ACTION` | `CASCADE` |
| [`_mig023_referral_contacts`](#_mig023_referral_contacts) | `application_id` | `job_applications(id)` | `NO ACTION` | `SET NULL` |
| [`ai_analysis_feedback_reports`](#ai_analysis_feedback_reports) | `analysis_id` | `analyses(id)` | `NO ACTION` | `CASCADE` |
| [`analysis_cache`](#analysis_cache) | `analysis_id` | `analyses(id)` | `NO ACTION` | `CASCADE` |
| [`announcement_dismissals`](#announcement_dismissals) | `announcement_id` | `announcements(id)` | `NO ACTION` | `CASCADE` |
| [`application_round_reflections`](#application_round_reflections) | `round_id` | `application_rounds(id)` | `NO ACTION` | `CASCADE` |
| [`application_round_reflections`](#application_round_reflections) | `application_id` | `job_applications(id)` | `NO ACTION` | `CASCADE` |
| [`application_rounds`](#application_rounds) | `application_id` | `job_applications(id)` | `NO ACTION` | `CASCADE` |
| [`interview_answers`](#interview_answers) | `session_id` | `interviews(id)` | `NO ACTION` | `CASCADE` |
| [`interview_flashcard_reviews`](#interview_flashcard_reviews) | `card_id` | `interview_flashcards(id)` | `NO ACTION` | `CASCADE` |
| [`interview_session_state`](#interview_session_state) | `analysis_id` | `analyses(id)` | `NO ACTION` | `CASCADE` |
| [`interviews`](#interviews) | `analysis_id` | `analyses(id)` | `NO ACTION` | `CASCADE` |
| [`job_application_activity_timeline`](#job_application_activity_timeline) | `application_id` | `job_applications(id)` | `NO ACTION` | `CASCADE` |
| [`job_application_contacts`](#job_application_contacts) | `application_id` | `job_applications(id)` | `NO ACTION` | `CASCADE` |
| [`peer_group_goals`](#peer_group_goals) | `group_id` | `peer_accountability_groups(id)` | `NO ACTION` | `CASCADE` |
| [`peer_group_member_progress`](#peer_group_member_progress) | `goal_id` | `peer_group_goals(id)` | `NO ACTION` | `CASCADE` |
| [`peer_group_members`](#peer_group_members) | `group_id` | `peer_accountability_groups(id)` | `NO ACTION` | `CASCADE` |
| [`placement_qa_answers`](#placement_qa_answers) | `question_id` | `placement_qa_questions(id)` | `NO ACTION` | `CASCADE` |
| [`referral_contacts`](#referral_contacts) | `application_id` | `job_applications(id)` | `NO ACTION` | `SET NULL` |
| [`secure_shared_reports`](#secure_shared_reports) | `analysis_id` | `analyses(id)` | `NO ACTION` | `CASCADE` |
| [`shared_report_views`](#shared_report_views) | `share_id` | `shared_reports(id)` | `NO ACTION` | `CASCADE` |
| [`shared_reports`](#shared_reports) | `analysis_id` | `analyses(id)` | `NO ACTION` | `CASCADE` |

## Database Indexes

| Table | Index Name | Unique | Origin | Columns |
|---|---|:---:|---|---|
| [`_mig023_ai_analysis_feedback_reports`](#_mig023_ai_analysis_feedback_reports) | `sqlite_autoindex__mig023_ai_analysis_feedback_reports_1` | YES | PRIMARY KEY autoindex | `report_id` |
| [`_mig023_app_round_reflections`](#_mig023_app_round_reflections) | `sqlite_autoindex__mig023_app_round_reflections_2` | YES | UNIQUE constraint | `round_id` |
| [`_mig023_app_round_reflections`](#_mig023_app_round_reflections) | `sqlite_autoindex__mig023_app_round_reflections_1` | YES | PRIMARY KEY autoindex | `id` |
| [`_mig023_app_timeline`](#_mig023_app_timeline) | `sqlite_autoindex__mig023_app_timeline_1` | YES | PRIMARY KEY autoindex | `id` |
| [`_mig023_application_rounds`](#_mig023_application_rounds) | `sqlite_autoindex__mig023_application_rounds_1` | YES | PRIMARY KEY autoindex | `id` |
| [`_mig023_interview_answers`](#_mig023_interview_answers) | `sqlite_autoindex__mig023_interview_answers_1` | YES | UNIQUE constraint | `session_id`, `question_index` |
| [`_mig023_interview_session_state`](#_mig023_interview_session_state) | `sqlite_autoindex__mig023_interview_session_state_1` | YES | PRIMARY KEY autoindex | `session_id` |
| [`_mig023_referral_contacts`](#_mig023_referral_contacts) | `sqlite_autoindex__mig023_referral_contacts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`account_lockouts`](#account_lockouts) | `idx_account_lockouts_until` | No | Explicit CREATE INDEX | `locked_until` |
| [`account_lockouts`](#account_lockouts) | `sqlite_autoindex_account_lockouts_1` | YES | PRIMARY KEY autoindex | `identifier` |
| [`account_recovery_codes`](#account_recovery_codes) | `idx_arc_user_batch` | No | Explicit CREATE INDEX | `user_id`, `generation_batch_id`, `is_consumed` |
| [`admin_invitation_audit_logs`](#admin_invitation_audit_logs) | `idx_audit_logs_action` | No | Explicit CREATE INDEX | `action` |
| [`admin_invitation_audit_logs`](#admin_invitation_audit_logs) | `sqlite_autoindex_admin_invitation_audit_logs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`admin_user_audit_logs`](#admin_user_audit_logs) | `idx_admin_user_audit_action` | No | Explicit CREATE INDEX | `action` |
| [`admin_user_audit_logs`](#admin_user_audit_logs) | `idx_admin_user_audit_created` | No | Explicit CREATE INDEX | `created_at` |
| [`admin_user_audit_logs`](#admin_user_audit_logs) | `idx_admin_user_audit_target` | No | Explicit CREATE INDEX | `target_user_id` |
| [`admin_user_audit_logs`](#admin_user_audit_logs) | `sqlite_autoindex_admin_user_audit_logs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`ai_analysis_feedback_reports`](#ai_analysis_feedback_reports) | `idx_ai_fb_analysis` | No | Explicit CREATE INDEX | `analysis_id` |
| [`ai_analysis_feedback_reports`](#ai_analysis_feedback_reports) | `idx_ai_fb_status` | No | Explicit CREATE INDEX | `status` |
| [`ai_analysis_feedback_reports`](#ai_analysis_feedback_reports) | `idx_ai_fb_student` | No | Explicit CREATE INDEX | `student_id` |
| [`ai_analysis_feedback_reports`](#ai_analysis_feedback_reports) | `sqlite_autoindex_ai_analysis_feedback_reports_1` | YES | PRIMARY KEY autoindex | `report_id` |
| [`ai_call_metrics`](#ai_call_metrics) | `idx_ai_metrics_agent` | No | Explicit CREATE INDEX | `agent_name` |
| [`ai_call_metrics`](#ai_call_metrics) | `idx_ai_metrics_error` | No | Explicit CREATE INDEX | `error_type` |
| [`ai_call_metrics`](#ai_call_metrics) | `idx_ai_metrics_feature` | No | Explicit CREATE INDEX | `feature` |
| [`ai_call_metrics`](#ai_call_metrics) | `idx_ai_metrics_outcome` | No | Explicit CREATE INDEX | `outcome` |
| [`ai_call_metrics`](#ai_call_metrics) | `idx_ai_metrics_success` | No | Explicit CREATE INDEX | `success` |
| [`ai_call_metrics`](#ai_call_metrics) | `idx_ai_metrics_timestamp` | No | Explicit CREATE INDEX | `timestamp` |
| [`ai_call_metrics`](#ai_call_metrics) | `sqlite_autoindex_ai_call_metrics_1` | YES | PRIMARY KEY autoindex | `id` |
| [`ai_quota_audit_logs`](#ai_quota_audit_logs) | `idx_quota_audit_created` | No | Explicit CREATE INDEX | `created_at` |
| [`ai_quota_audit_logs`](#ai_quota_audit_logs) | `idx_quota_audit_target` | No | Explicit CREATE INDEX | `target_user_id` |
| [`ai_quota_audit_logs`](#ai_quota_audit_logs) | `sqlite_autoindex_ai_quota_audit_logs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`analyses`](#analyses) | `idx_analyses_created_at` | No | Explicit CREATE INDEX | `created_at` |
| [`analyses`](#analyses) | `idx_analyses_student_company` | No | Explicit CREATE INDEX | `student_id`, `company_name`, `created_at` |
| [`analyses`](#analyses) | `idx_analyses_student_created` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`analyses`](#analyses) | `idx_analyses_student_version` | No | Explicit CREATE INDEX | `student_id`, `version_number` |
| [`analyses`](#analyses) | `sqlite_autoindex_analyses_1` | YES | PRIMARY KEY autoindex | `id` |
| [`analysis_annotations`](#analysis_annotations) | `idx_analysis_annotations_owner` | No | Explicit CREATE INDEX | `student_id`, `analysis_id`, `updated_at` |
| [`analysis_annotations`](#analysis_annotations) | `sqlite_autoindex_analysis_annotations_1` | YES | PRIMARY KEY autoindex | `id` |
| [`analysis_cache`](#analysis_cache) | `idx_analysis_cache_expires` | No | Explicit CREATE INDEX | `expires_at` |
| [`analysis_cache`](#analysis_cache) | `idx_analysis_cache_hash` | No | Explicit CREATE INDEX | `input_hash` |
| [`analysis_cache`](#analysis_cache) | `sqlite_autoindex_analysis_cache_1` | YES | PRIMARY KEY autoindex | `input_hash`, `student_id` |
| [`analysis_hash_cache`](#analysis_hash_cache) | `idx_analysis_hash_lookup` | No | Explicit CREATE INDEX | `input_hash`, `student_id`, `prompt_version` |
| [`analysis_hash_cache`](#analysis_hash_cache) | `sqlite_autoindex_analysis_hash_cache_1` | YES | PRIMARY KEY autoindex | `cache_key` |
| [`analysis_records`](#analysis_records) | `sqlite_autoindex_analysis_records_1` | YES | PRIMARY KEY autoindex | `id` |
| [`analysis_reproducibility_records`](#analysis_reproducibility_records) | `idx_arr_analysis_id` | No | Explicit CREATE INDEX | `analysis_id` |
| [`analysis_reproducibility_records`](#analysis_reproducibility_records) | `idx_arr_input_fp` | No | Explicit CREATE INDEX | `student_id`, `input_fingerprint` |
| [`analysis_section_feedback`](#analysis_section_feedback) | `idx_section_feedback_analysis` | No | Explicit CREATE INDEX | `analysis_id` |
| [`analysis_section_feedback`](#analysis_section_feedback) | `idx_section_feedback_section` | No | Explicit CREATE INDEX | `section` |
| [`analysis_section_feedback`](#analysis_section_feedback) | `sqlite_autoindex_analysis_section_feedback_1` | YES | UNIQUE constraint | `analysis_id`, `user_id`, `section` |
| [`analysis_version_metadata`](#analysis_version_metadata) | `idx_avm_analysis_id` | No | Explicit CREATE INDEX | `analysis_id` |
| [`announcement_audit_logs`](#announcement_audit_logs) | `idx_announcement_audit_admin` | No | Explicit CREATE INDEX | `admin_id` |
| [`announcement_audit_logs`](#announcement_audit_logs) | `idx_announcement_audit_ann` | No | Explicit CREATE INDEX | `announcement_id` |
| [`announcement_audit_logs`](#announcement_audit_logs) | `idx_announcement_audit_created` | No | Explicit CREATE INDEX | `created_at` |
| [`announcement_audit_logs`](#announcement_audit_logs) | `sqlite_autoindex_announcement_audit_logs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`announcement_dismissals`](#announcement_dismissals) | `idx_announcement_dismissals_announcement` | No | Explicit CREATE INDEX | `announcement_id` |
| [`announcement_dismissals`](#announcement_dismissals) | `idx_announcement_dismissals_user` | No | Explicit CREATE INDEX | `user_id` |
| [`announcement_dismissals`](#announcement_dismissals) | `sqlite_autoindex_announcement_dismissals_2` | YES | UNIQUE constraint | `announcement_id`, `user_id` |
| [`announcement_dismissals`](#announcement_dismissals) | `sqlite_autoindex_announcement_dismissals_1` | YES | PRIMARY KEY autoindex | `id` |
| [`announcement_webhook_channels`](#announcement_webhook_channels) | `sqlite_autoindex_announcement_webhook_channels_1` | YES | PRIMARY KEY autoindex | `id` |
| [`announcement_webhook_deliveries`](#announcement_webhook_deliveries) | `idx_wh_deliveries_created` | No | Explicit CREATE INDEX | `created_at` |
| [`announcement_webhook_deliveries`](#announcement_webhook_deliveries) | `idx_wh_deliveries_status` | No | Explicit CREATE INDEX | `status`, `last_attempt_at` |
| [`announcement_webhook_deliveries`](#announcement_webhook_deliveries) | `sqlite_autoindex_announcement_webhook_deliveries_2` | YES | UNIQUE constraint | `channel_id`, `announcement_id` |
| [`announcement_webhook_deliveries`](#announcement_webhook_deliveries) | `sqlite_autoindex_announcement_webhook_deliveries_1` | YES | PRIMARY KEY autoindex | `id` |
| [`announcements`](#announcements) | `idx_announcements_created` | No | Explicit CREATE INDEX | `created_at` |
| [`announcements`](#announcements) | `idx_announcements_window` | No | Explicit CREATE INDEX | `is_active`, `start_time`, `end_time` |
| [`announcements`](#announcements) | `sqlite_autoindex_announcements_1` | YES | PRIMARY KEY autoindex | `id` |
| [`api_retry_records`](#api_retry_records) | `idx_api_retry_records_expires` | No | Explicit CREATE INDEX | `expires_at` |
| [`api_retry_records`](#api_retry_records) | `idx_api_retry_records_idempotency` | No | Explicit CREATE INDEX | `idempotency_key` |
| [`api_retry_records`](#api_retry_records) | `idx_api_retry_records_user` | No | Explicit CREATE INDEX | `user_id`, `status` |
| [`api_retry_records`](#api_retry_records) | `sqlite_autoindex_api_retry_records_2` | YES | UNIQUE constraint | `idempotency_key` |
| [`api_retry_records`](#api_retry_records) | `sqlite_autoindex_api_retry_records_1` | YES | PRIMARY KEY autoindex | `id` |
| [`application_deadline_reminders`](#application_deadline_reminders) | `idx_reminders_date` | No | Explicit CREATE INDEX | `deadline_date` |
| [`application_deadline_reminders`](#application_deadline_reminders) | `idx_reminders_student` | No | Explicit CREATE INDEX | `student_id`, `is_acknowledged` |
| [`application_deadline_reminders`](#application_deadline_reminders) | `sqlite_autoindex_application_deadline_reminders_2` | YES | UNIQUE constraint | `student_id`, `source_id`, `deadline_date` |
| [`application_deadline_reminders`](#application_deadline_reminders) | `sqlite_autoindex_application_deadline_reminders_1` | YES | PRIMARY KEY autoindex | `id` |
| [`application_error_logs`](#application_error_logs) | `idx_err_ref_created` | No | Explicit CREATE INDEX | `created_at` |
| [`application_error_logs`](#application_error_logs) | `idx_err_ref_user` | No | Explicit CREATE INDEX | `user_id` |
| [`application_error_logs`](#application_error_logs) | `sqlite_autoindex_application_error_logs_1` | YES | PRIMARY KEY autoindex | `reference_id` |
| [`application_offer_decision_notes`](#application_offer_decision_notes) | `idx_aodn_user` | No | Explicit CREATE INDEX | `user_id` |
| [`application_round_reflections`](#application_round_reflections) | `idx_reflections_app_student` | No | Explicit CREATE INDEX | `application_id`, `student_id` |
| [`application_round_reflections`](#application_round_reflections) | `idx_reflections_student_created` | No | Explicit CREATE INDEX | `student_id`, `updated_at` |
| [`application_round_reflections`](#application_round_reflections) | `sqlite_autoindex_application_round_reflections_2` | YES | UNIQUE constraint | `round_id` |
| [`application_round_reflections`](#application_round_reflections) | `sqlite_autoindex_application_round_reflections_1` | YES | PRIMARY KEY autoindex | `id` |
| [`application_rounds`](#application_rounds) | `idx_app_rounds_app_student` | No | Explicit CREATE INDEX | `application_id`, `student_id`, `round_number` |
| [`application_rounds`](#application_rounds) | `sqlite_autoindex_application_rounds_1` | YES | PRIMARY KEY autoindex | `id` |
| [`application_stage_history`](#application_stage_history) | `idx_ash_user_app` | No | Explicit CREATE INDEX | `user_id`, `application_id` |
| [`aptitude_attempts`](#aptitude_attempts) | `idx_aptitude_student` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`aptitude_attempts`](#aptitude_attempts) | `sqlite_autoindex_aptitude_attempts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`async_analysis_tasks`](#async_analysis_tasks) | `sqlite_autoindex_async_analysis_tasks_1` | YES | PRIMARY KEY autoindex | `task_id` |
| [`auth_sessions`](#auth_sessions) | `idx_auth_sessions_active` | No | Explicit CREATE INDEX | `user_id`, `revoked_at`, `last_seen_at` |
| [`auth_sessions`](#auth_sessions) | `idx_auth_sessions_user` | No | Explicit CREATE INDEX | `user_id`, `last_seen_at` |
| [`auth_sessions`](#auth_sessions) | `sqlite_autoindex_auth_sessions_2` | YES | UNIQUE constraint | `token_hash` |
| [`auth_sessions`](#auth_sessions) | `sqlite_autoindex_auth_sessions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`batch_comparisons`](#batch_comparisons) | `idx_batch_comparisons_created` | No | Explicit CREATE INDEX | `created_at` |
| [`batch_comparisons`](#batch_comparisons) | `sqlite_autoindex_batch_comparisons_1` | YES | PRIMARY KEY autoindex | `id` |
| [`bookmarked_coding_questions`](#bookmarked_coding_questions) | `idx_bm_folder` | No | Explicit CREATE INDEX | `student_id`, `folder_id` |
| [`bookmarked_coding_questions`](#bookmarked_coding_questions) | `sqlite_autoindex_bookmarked_coding_questions_2` | YES | UNIQUE constraint | `student_id`, `problem_id` |
| [`bookmarked_coding_questions`](#bookmarked_coding_questions) | `sqlite_autoindex_bookmarked_coding_questions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`bookmarked_interview_questions`](#bookmarked_interview_questions) | `idx_interview_bookmarks_practiced` | No | Explicit CREATE INDEX | `student_id`, `is_practiced`, `created_at` |
| [`bookmarked_interview_questions`](#bookmarked_interview_questions) | `idx_interview_bookmarks_student` | No | Explicit CREATE INDEX | `student_id`, `category`, `created_at` |
| [`bookmarked_interview_questions`](#bookmarked_interview_questions) | `sqlite_autoindex_bookmarked_interview_questions_2` | YES | UNIQUE constraint | `student_id`, `question_id` |
| [`bookmarked_interview_questions`](#bookmarked_interview_questions) | `sqlite_autoindex_bookmarked_interview_questions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`bulk_application_action_logs`](#bulk_application_action_logs) | `idx_baal_user` | No | Explicit CREATE INDEX | `user_id` |
| [`campus_interview_experiences`](#campus_interview_experiences) | `idx_campus_exp_company` | No | Explicit CREATE INDEX | `company_name` |
| [`campus_interview_experiences`](#campus_interview_experiences) | `idx_campus_exp_verdict` | No | Explicit CREATE INDEX | `verdict` |
| [`campus_interview_experiences`](#campus_interview_experiences) | `sqlite_autoindex_campus_interview_experiences_1` | YES | PRIMARY KEY autoindex | `id` |
| [`career_preferences`](#career_preferences) | `sqlite_autoindex_career_preferences_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`changelog_user_state`](#changelog_user_state) | `sqlite_autoindex_changelog_user_state_1` | YES | PRIMARY KEY autoindex | `user_id` |
| [`coding_bookmark_folders`](#coding_bookmark_folders) | `idx_folder_student` | No | Explicit CREATE INDEX | `student_id` |
| [`coding_bookmark_folders`](#coding_bookmark_folders) | `sqlite_autoindex_coding_bookmark_folders_2` | YES | UNIQUE constraint | `student_id`, `name` |
| [`coding_bookmark_folders`](#coding_bookmark_folders) | `sqlite_autoindex_coding_bookmark_folders_1` | YES | PRIMARY KEY autoindex | `id` |
| [`coding_profile_handles`](#coding_profile_handles) | `sqlite_autoindex_coding_profile_handles_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`coding_spaced_repetition`](#coding_spaced_repetition) | `idx_csr_user_due` | No | Explicit CREATE INDEX | `user_id`, `next_review_at`, `status` |
| [`coding_spaced_repetition`](#coding_spaced_repetition) | `sqlite_autoindex_coding_spaced_repetition_1` | YES | UNIQUE constraint | `user_id`, `problem_id` |
| [`coding_submissions`](#coding_submissions) | `idx_coding_subs_analysis` | No | Explicit CREATE INDEX | `analysis_id` |
| [`coding_submissions`](#coding_submissions) | `idx_coding_subs_student` | No | Explicit CREATE INDEX | `student_id`, `submitted_at` |
| [`coding_submissions`](#coding_submissions) | `sqlite_autoindex_coding_submissions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`cohort_benchmarks`](#cohort_benchmarks) | `idx_cohort_analysis_id` | No | Explicit CREATE INDEX | `analysis_id` |
| [`cohort_benchmarks`](#cohort_benchmarks) | `idx_cohort_dept_score` | No | Explicit CREATE INDEX | `department`, `overall_score` |
| [`cohort_benchmarks`](#cohort_benchmarks) | `idx_cohort_dept_year` | No | Explicit CREATE INDEX | `department`, `grad_year` |
| [`cohort_benchmarks`](#cohort_benchmarks) | `idx_cohort_overall` | No | Explicit CREATE INDEX | `overall_score` |
| [`cohort_benchmarks`](#cohort_benchmarks) | `sqlite_autoindex_cohort_benchmarks_1` | YES | PRIMARY KEY autoindex | `id` |
| [`company_change_events`](#company_change_events) | `idx_change_events_company` | No | Explicit CREATE INDEX | `company_id`, `created_at` |
| [`company_change_events`](#company_change_events) | `sqlite_autoindex_company_change_events_1` | YES | UNIQUE constraint | `company_id`, `change_fingerprint` |
| [`company_eligibility_rules`](#company_eligibility_rules) | `idx_company_elig_user` | No | Explicit CREATE INDEX | `user_id` |
| [`company_eligibility_rules`](#company_eligibility_rules) | `idx_eligibility_rules_user` | No | Explicit CREATE INDEX | `user_id`, `created_at` |
| [`company_eligibility_rules`](#company_eligibility_rules) | `sqlite_autoindex_company_eligibility_rules_1` | YES | PRIMARY KEY autoindex | `id` |
| [`company_import_audit_logs`](#company_import_audit_logs) | `idx_company_import_audit_created` | No | Explicit CREATE INDEX | `created_at` |
| [`company_import_audit_logs`](#company_import_audit_logs) | `sqlite_autoindex_company_import_audit_logs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`company_ppt_notes`](#company_ppt_notes) | `idx_company_ppt_notes_user` | No | Explicit CREATE INDEX | `user_id` |
| [`company_ppt_notes`](#company_ppt_notes) | `sqlite_autoindex_company_ppt_notes_1` | YES | PRIMARY KEY autoindex | `id` |
| [`company_preparation_checklists`](#company_preparation_checklists) | `idx_checklist_student_comp` | YES | Explicit CREATE UNIQUE INDEX | `student_id`, `company_name` |
| [`company_preparation_checklists`](#company_preparation_checklists) | `sqlite_autoindex_company_preparation_checklists_1` | YES | PRIMARY KEY autoindex | `id` |
| [`company_profile_suggestions`](#company_profile_suggestions) | `idx_comp_sugg_name` | No | Explicit CREATE INDEX | `company_name` |
| [`company_profile_suggestions`](#company_profile_suggestions) | `idx_comp_sugg_status` | No | Explicit CREATE INDEX | `status`, `created_at` |
| [`company_profile_suggestions`](#company_profile_suggestions) | `idx_comp_sugg_submitter` | No | Explicit CREATE INDEX | `submitter_id`, `created_at` |
| [`company_profile_suggestions`](#company_profile_suggestions) | `sqlite_autoindex_company_profile_suggestions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`company_profiles`](#company_profiles) | `idx_comp_prof_active` | No | Explicit CREATE INDEX | `is_active` |
| [`company_profiles`](#company_profiles) | `idx_comp_prof_name` | No | Explicit CREATE INDEX | `company_name` |
| [`company_profiles`](#company_profiles) | `idx_comp_prof_tier` | No | Explicit CREATE INDEX | `hiring_tier` |
| [`company_profiles`](#company_profiles) | `sqlite_autoindex_company_profiles_2` | YES | UNIQUE constraint | `company_name` |
| [`company_profiles`](#company_profiles) | `sqlite_autoindex_company_profiles_1` | YES | PRIMARY KEY autoindex | `id` |
| [`cs_flashcard_progress`](#cs_flashcard_progress) | `sqlite_autoindex_cs_flashcard_progress_1` | YES | PRIMARY KEY autoindex | `user_id`, `card_id` |
| [`csp_violation_summaries`](#csp_violation_summaries) | `sqlite_autoindex_csp_violation_summaries_2` | YES | UNIQUE constraint | `directive`, `blocked_host` |
| [`csp_violation_summaries`](#csp_violation_summaries) | `sqlite_autoindex_csp_violation_summaries_1` | YES | PRIMARY KEY autoindex | `id` |
| [`custom_question_packs`](#custom_question_packs) | `sqlite_autoindex_custom_question_packs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`custom_topic_practice_sessions`](#custom_topic_practice_sessions) | `idx_practice_student` | No | Explicit CREATE INDEX | `student_id`, `topic_key` |
| [`custom_topic_practice_sessions`](#custom_topic_practice_sessions) | `sqlite_autoindex_custom_topic_practice_sessions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`daily_placement_prep_tasks`](#daily_placement_prep_tasks) | `idx_dppt_user_date` | No | Explicit CREATE INDEX | `user_id`, `task_date` |
| [`daily_placement_prep_tasks`](#daily_placement_prep_tasks) | `sqlite_autoindex_daily_placement_prep_tasks_1` | YES | UNIQUE constraint | `user_id`, `task_date`, `title` |
| [`daily_prep_checkins`](#daily_prep_checkins) | `idx_daily_checkins_user_date` | No | Explicit CREATE INDEX | `user_id`, `checkin_date` |
| [`daily_prep_checkins`](#daily_prep_checkins) | `sqlite_autoindex_daily_prep_checkins_1` | YES | PRIMARY KEY autoindex | `id` |
| [`daily_question_submissions`](#daily_question_submissions) | `idx_qotd_date` | No | Explicit CREATE INDEX | `question_date` |
| [`daily_question_submissions`](#daily_question_submissions) | `idx_qotd_student_date` | No | Explicit CREATE INDEX | `student_id`, `question_date` |
| [`daily_question_submissions`](#daily_question_submissions) | `sqlite_autoindex_daily_question_submissions_1` | YES | UNIQUE constraint | `student_id`, `question_date` |
| [`daily_user_ai_usage`](#daily_user_ai_usage) | `idx_daily_quota_user_date` | No | Explicit CREATE INDEX | `user_id`, `usage_date` |
| [`daily_user_ai_usage`](#daily_user_ai_usage) | `sqlite_autoindex_daily_user_ai_usage_2` | YES | UNIQUE constraint | `user_id`, `operation`, `usage_date` |
| [`daily_user_ai_usage`](#daily_user_ai_usage) | `sqlite_autoindex_daily_user_ai_usage_1` | YES | PRIMARY KEY autoindex | `id` |
| [`demo_accounts`](#demo_accounts) | `sqlite_autoindex_demo_accounts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`deprecated_api_metrics`](#deprecated_api_metrics) | `idx_deprecated_metrics_endpoint` | No | Explicit CREATE INDEX | `endpoint` |
| [`deprecated_api_metrics`](#deprecated_api_metrics) | `idx_deprecated_metrics_item` | No | Explicit CREATE INDEX | `item_type`, `item_name` |
| [`deprecated_api_metrics`](#deprecated_api_metrics) | `idx_deprecated_metrics_ts` | No | Explicit CREATE INDEX | `timestamp` |
| [`deprecated_api_metrics`](#deprecated_api_metrics) | `sqlite_autoindex_deprecated_api_metrics_1` | YES | PRIMARY KEY autoindex | `id` |
| [`drive_day_checklists`](#drive_day_checklists) | `idx_drive_day_checklists_app` | No | Explicit CREATE INDEX | `application_id` |
| [`drive_day_checklists`](#drive_day_checklists) | `idx_drive_day_checklists_student` | No | Explicit CREATE INDEX | `student_id` |
| [`drive_day_checklists`](#drive_day_checklists) | `sqlite_autoindex_drive_day_checklists_2` | YES | UNIQUE constraint | `student_id`, `application_id` |
| [`drive_day_checklists`](#drive_day_checklists) | `sqlite_autoindex_drive_day_checklists_1` | YES | PRIMARY KEY autoindex | `id` |
| [`drive_logistics_plans`](#drive_logistics_plans) | `idx_drive_logistics_user` | No | Explicit CREATE INDEX | `user_id` |
| [`drive_logistics_plans`](#drive_logistics_plans) | `sqlite_autoindex_drive_logistics_plans_1` | YES | PRIMARY KEY autoindex | `id` |
| [`dsa_topic_progress`](#dsa_topic_progress) | `sqlite_autoindex_dsa_topic_progress_1` | YES | PRIMARY KEY autoindex | `user_id`, `topic_id` |
| [`email_notification_preferences`](#email_notification_preferences) | `sqlite_autoindex_email_notification_preferences_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`email_verification_tokens`](#email_verification_tokens) | `idx_email_verif_tokens` | No | Explicit CREATE INDEX | `token_hash` |
| [`email_verification_tokens`](#email_verification_tokens) | `sqlite_autoindex_email_verification_tokens_2` | YES | UNIQUE constraint | `token_hash` |
| [`email_verification_tokens`](#email_verification_tokens) | `sqlite_autoindex_email_verification_tokens_1` | YES | PRIMARY KEY autoindex | `id` |
| [`email_writing_attempts`](#email_writing_attempts) | `idx_ew_attempts_student_scenario` | No | Explicit CREATE INDEX | `student_id`, `scenario_id`, `created_at` |
| [`email_writing_attempts`](#email_writing_attempts) | `sqlite_autoindex_email_writing_attempts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`experience_moderation_logs`](#experience_moderation_logs) | `idx_mod_logs_exp` | No | Explicit CREATE INDEX | `experience_id` |
| [`experience_moderation_logs`](#experience_moderation_logs) | `sqlite_autoindex_experience_moderation_logs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`explanation_feedback`](#explanation_feedback) | `sqlite_autoindex_explanation_feedback_1` | YES | PRIMARY KEY autoindex | `user_id`, `explanation_id` |
| [`extempore_attempts`](#extempore_attempts) | `idx_extempore_student_created` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`extempore_attempts`](#extempore_attempts) | `sqlite_autoindex_extempore_attempts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`faculty_interventions`](#faculty_interventions) | `idx_fac_int_category` | No | Explicit CREATE INDEX | `category` |
| [`faculty_interventions`](#faculty_interventions) | `idx_fac_int_status` | No | Explicit CREATE INDEX | `status`, `urgency_level` |
| [`faculty_interventions`](#faculty_interventions) | `idx_fac_int_student` | No | Explicit CREATE INDEX | `student_id`, `category` |
| [`faculty_interventions`](#faculty_interventions) | `sqlite_autoindex_faculty_interventions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`failed_login_attempts`](#failed_login_attempts) | `idx_failed_login_ident_time` | No | Explicit CREATE INDEX | `identifier`, `attempted_at` |
| [`failed_login_attempts`](#failed_login_attempts) | `idx_failed_login_ip_time` | No | Explicit CREATE INDEX | `ip_address`, `attempted_at` |
| [`feature_flag_audit_logs`](#feature_flag_audit_logs) | `idx_ff_audit_created` | No | Explicit CREATE INDEX | `created_at` |
| [`feature_flag_audit_logs`](#feature_flag_audit_logs) | `idx_ff_audit_flag` | No | Explicit CREATE INDEX | `flag_key` |
| [`feature_flag_audit_logs`](#feature_flag_audit_logs) | `sqlite_autoindex_feature_flag_audit_logs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`feature_flags`](#feature_flags) | `sqlite_autoindex_feature_flags_1` | YES | PRIMARY KEY autoindex | `key` |
| [`feature_usage_daily`](#feature_usage_daily) | `idx_feature_usage_daily_date` | No | Explicit CREATE INDEX | `usage_date` |
| [`feature_usage_daily`](#feature_usage_daily) | `sqlite_autoindex_feature_usage_daily_1` | YES | PRIMARY KEY autoindex | `usage_date`, `feature_key` |
| [`feature_usage_settings`](#feature_usage_settings) | `sqlite_autoindex_feature_usage_settings_1` | YES | PRIMARY KEY autoindex | `setting_key` |
| [`gd_practice_attempts`](#gd_practice_attempts) | `idx_gd_attempts_student` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`gd_practice_attempts`](#gd_practice_attempts) | `sqlite_autoindex_gd_practice_attempts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`gd_practice_sessions`](#gd_practice_sessions) | `sqlite_autoindex_gd_practice_sessions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`gemini_api_logs`](#gemini_api_logs) | `idx_gemini_api_logs_created` | No | Explicit CREATE INDEX | `created_at` |
| [`gemini_api_logs`](#gemini_api_logs) | `idx_gemini_api_logs_status` | No | Explicit CREATE INDEX | `status` |
| [`gemini_api_logs`](#gemini_api_logs) | `sqlite_autoindex_gemini_api_logs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`hackathon_achievements`](#hackathon_achievements) | `idx_hackathons_student_result` | No | Explicit CREATE INDEX | `student_id`, `result` |
| [`hackathon_achievements`](#hackathon_achievements) | `idx_hackathons_student_year` | No | Explicit CREATE INDEX | `student_id`, `event_year`, `event_date` |
| [`hackathon_achievements`](#hackathon_achievements) | `sqlite_autoindex_hackathon_achievements_1` | YES | PRIMARY KEY autoindex | `id` |
| [`in_app_notifications`](#in_app_notifications) | `idx_ian_student_read` | No | Explicit CREATE INDEX | `student_id`, `is_read` |
| [`inactive_account_warnings`](#inactive_account_warnings) | `idx_inactive_warnings_user` | No | Explicit CREATE INDEX | `user_id` |
| [`inactive_account_warnings`](#inactive_account_warnings) | `sqlite_autoindex_inactive_account_warnings_1` | YES | UNIQUE constraint | `user_id`, `threshold_days` |
| [`interview_answers`](#interview_answers) | `sqlite_autoindex_interview_answers_1` | YES | UNIQUE constraint | `session_id`, `question_index` |
| [`interview_communication_feedback`](#interview_communication_feedback) | `idx_icf_user_sess` | No | Explicit CREATE INDEX | `user_id`, `session_id` |
| [`interview_experience_helpful_votes`](#interview_experience_helpful_votes) | `idx_helpful_votes_exp` | No | Explicit CREATE INDEX | `experience_id` |
| [`interview_experience_helpful_votes`](#interview_experience_helpful_votes) | `idx_helpful_votes_student` | No | Explicit CREATE INDEX | `student_id` |
| [`interview_experience_helpful_votes`](#interview_experience_helpful_votes) | `sqlite_autoindex_interview_experience_helpful_votes_2` | YES | UNIQUE constraint | `experience_id`, `student_id` |
| [`interview_experience_helpful_votes`](#interview_experience_helpful_votes) | `sqlite_autoindex_interview_experience_helpful_votes_1` | YES | PRIMARY KEY autoindex | `id` |
| [`interview_experiences`](#interview_experiences) | `idx_exp_mod_flagged` | No | Explicit CREATE INDEX | `reported_flag` |
| [`interview_experiences`](#interview_experiences) | `idx_exp_mod_status` | No | Explicit CREATE INDEX | `moderation_status` |
| [`interview_experiences`](#interview_experiences) | `idx_experiences_company` | No | Explicit CREATE INDEX | `company_name`, `interview_date` |
| [`interview_experiences`](#interview_experiences) | `idx_experiences_helpful` | No | Explicit CREATE INDEX | `helpful_count`, `interview_date` |
| [`interview_experiences`](#interview_experiences) | `idx_experiences_reported_date` | No | Explicit CREATE INDEX | `reported_flag`, `interview_date`, `created_at` |
| [`interview_experiences`](#interview_experiences) | `idx_experiences_student` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`interview_experiences`](#interview_experiences) | `sqlite_autoindex_interview_experiences_1` | YES | PRIMARY KEY autoindex | `id` |
| [`interview_flashcards`](#interview_flashcards) | `idx_interview_fc_student_due` | No | Explicit CREATE INDEX | `student_id`, `next_review_at`, `status` |
| [`interview_flashcards`](#interview_flashcards) | `idx_interview_fc_student_status` | No | Explicit CREATE INDEX | `student_id`, `status` |
| [`interview_flashcards`](#interview_flashcards) | `sqlite_autoindex_interview_flashcards_1` | YES | UNIQUE constraint | `student_id`, `question_hash` |
| [`interview_preparation_notes`](#interview_preparation_notes) | `idx_prep_notes_student_cat_updated` | No | Explicit CREATE INDEX | `student_id`, `category`, `updated_at` |
| [`interview_preparation_notes`](#interview_preparation_notes) | `idx_prep_notes_student_category` | No | Explicit CREATE INDEX | `student_id`, `category` |
| [`interview_preparation_notes`](#interview_preparation_notes) | `idx_prep_notes_student_created` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`interview_preparation_notes`](#interview_preparation_notes) | `idx_prep_notes_student_updated` | No | Explicit CREATE INDEX | `student_id`, `updated_at`, `created_at` |
| [`interview_preparation_notes`](#interview_preparation_notes) | `sqlite_autoindex_interview_preparation_notes_1` | YES | PRIMARY KEY autoindex | `id` |
| [`interview_recovery_sessions`](#interview_recovery_sessions) | `sqlite_autoindex_interview_recovery_sessions_1` | YES | PRIMARY KEY autoindex | `session_key` |
| [`interview_session_state`](#interview_session_state) | `idx_sess_state_analysis` | No | Explicit CREATE INDEX | `analysis_id` |
| [`interview_session_state`](#interview_session_state) | `idx_sess_state_student` | No | Explicit CREATE INDEX | `student_id`, `status` |
| [`interview_session_state`](#interview_session_state) | `sqlite_autoindex_interview_session_state_1` | YES | PRIMARY KEY autoindex | `session_id` |
| [`interviews`](#interviews) | `idx_interviews_analysis_completed` | No | Explicit CREATE INDEX | `analysis_id`, `completed` |
| [`interviews`](#interviews) | `idx_interviews_analysis_id` | No | Explicit CREATE INDEX | `analysis_id` |
| [`interviews`](#interviews) | `sqlite_autoindex_interviews_1` | YES | PRIMARY KEY autoindex | `id` |
| [`job_application_activity_timeline`](#job_application_activity_timeline) | `idx_timeline_app` | No | Explicit CREATE INDEX | `application_id`, `created_at` |
| [`job_application_activity_timeline`](#job_application_activity_timeline) | `idx_timeline_student` | No | Explicit CREATE INDEX | `student_id` |
| [`job_application_activity_timeline`](#job_application_activity_timeline) | `sqlite_autoindex_job_application_activity_timeline_1` | YES | PRIMARY KEY autoindex | `id` |
| [`job_application_contacts`](#job_application_contacts) | `idx_job_app_contacts_app` | No | Explicit CREATE INDEX | `application_id`, `student_id` |
| [`job_application_contacts`](#job_application_contacts) | `sqlite_autoindex_job_application_contacts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`job_applications`](#job_applications) | `idx_job_applications_student` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`job_applications`](#job_applications) | `idx_job_apps_company` | No | Explicit CREATE INDEX | `student_id`, `company_name` |
| [`job_applications`](#job_applications) | `idx_job_apps_resume_analysis` | No | Explicit CREATE INDEX | `resume_analysis_id` |
| [`job_applications`](#job_applications) | `idx_job_apps_student_appdate` | No | Explicit CREATE INDEX | `student_id`, `application_date`, `created_at` |
| [`job_applications`](#job_applications) | `idx_job_apps_student_status` | No | Explicit CREATE INDEX | `student_id`, `status` |
| [`job_applications`](#job_applications) | `sqlite_autoindex_job_applications_1` | YES | PRIMARY KEY autoindex | `id` |
| [`mock_assessment_attempts`](#mock_assessment_attempts) | `idx_mock_assess_student` | No | Explicit CREATE INDEX | `student_id`, `submitted_at` |
| [`mock_assessment_attempts`](#mock_assessment_attempts) | `sqlite_autoindex_mock_assessment_attempts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`mock_interview_scorecards`](#mock_interview_scorecards) | `idx_mock_rubric_user` | No | Explicit CREATE INDEX | `user_id`, `created_at` |
| [`mock_interview_scorecards`](#mock_interview_scorecards) | `sqlite_autoindex_mock_interview_scorecards_1` | YES | PRIMARY KEY autoindex | `id` |
| [`multi_role_comparisons`](#multi_role_comparisons) | `idx_role_comp_student` | No | Explicit CREATE INDEX | `student_id` |
| [`multi_role_comparisons`](#multi_role_comparisons) | `sqlite_autoindex_multi_role_comparisons_1` | YES | PRIMARY KEY autoindex | `id` |
| [`notification_delivery_logs`](#notification_delivery_logs) | `idx_ndl_student_status` | No | Explicit CREATE INDEX | `student_id`, `status` |
| [`onboarding_milestones`](#onboarding_milestones) | `idx_onboarding_user` | No | Explicit CREATE INDEX | `user_id`, `phase_key`, `created_at` |
| [`onboarding_milestones`](#onboarding_milestones) | `idx_onboarding_user_phase` | No | Explicit CREATE INDEX | `user_id`, `phase_order` |
| [`onboarding_milestones`](#onboarding_milestones) | `sqlite_autoindex_onboarding_milestones_1` | YES | PRIMARY KEY autoindex | `id` |
| [`open_source_checklist_progress`](#open_source_checklist_progress) | `sqlite_autoindex_open_source_checklist_progress_1` | YES | PRIMARY KEY autoindex | `student_id`, `item_id` |
| [`output_prediction_attempts`](#output_prediction_attempts) | `idx_output_pred_student_created` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`output_prediction_attempts`](#output_prediction_attempts) | `idx_output_pred_student_topic` | No | Explicit CREATE INDEX | `student_id`, `topic` |
| [`output_prediction_attempts`](#output_prediction_attempts) | `sqlite_autoindex_output_prediction_attempts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`password_reset_tokens`](#password_reset_tokens) | `idx_pwd_reset_tokens` | No | Explicit CREATE INDEX | `token_hash` |
| [`password_reset_tokens`](#password_reset_tokens) | `sqlite_autoindex_password_reset_tokens_2` | YES | UNIQUE constraint | `token_hash` |
| [`password_reset_tokens`](#password_reset_tokens) | `sqlite_autoindex_password_reset_tokens_1` | YES | PRIMARY KEY autoindex | `id` |
| [`peer_accountability_groups`](#peer_accountability_groups) | `idx_peer_groups_creator` | No | Explicit CREATE INDEX | `creator_student_id` |
| [`peer_accountability_groups`](#peer_accountability_groups) | `idx_peer_groups_invite` | No | Explicit CREATE INDEX | `invite_code` |
| [`peer_accountability_groups`](#peer_accountability_groups) | `sqlite_autoindex_peer_accountability_groups_2` | YES | UNIQUE constraint | `invite_code` |
| [`peer_accountability_groups`](#peer_accountability_groups) | `sqlite_autoindex_peer_accountability_groups_1` | YES | PRIMARY KEY autoindex | `id` |
| [`peer_feedback_requests`](#peer_feedback_requests) | `idx_pfr_token` | No | Explicit CREATE INDEX | `share_token` |
| [`peer_feedback_requests`](#peer_feedback_requests) | `sqlite_autoindex_peer_feedback_requests_1` | YES | UNIQUE constraint | `share_token` |
| [`peer_feedback_submissions`](#peer_feedback_submissions) | `idx_pfs_token` | No | Explicit CREATE INDEX | `share_token` |
| [`peer_group_goals`](#peer_group_goals) | `idx_peer_goals_group` | No | Explicit CREATE INDEX | `group_id` |
| [`peer_group_goals`](#peer_group_goals) | `sqlite_autoindex_peer_group_goals_1` | YES | PRIMARY KEY autoindex | `id` |
| [`peer_group_member_progress`](#peer_group_member_progress) | `idx_peer_progress_goal_student` | No | Explicit CREATE INDEX | `goal_id`, `student_id` |
| [`peer_group_member_progress`](#peer_group_member_progress) | `idx_peer_progress_student` | No | Explicit CREATE INDEX | `student_id` |
| [`peer_group_member_progress`](#peer_group_member_progress) | `sqlite_autoindex_peer_group_member_progress_2` | YES | UNIQUE constraint | `goal_id`, `student_id` |
| [`peer_group_member_progress`](#peer_group_member_progress) | `sqlite_autoindex_peer_group_member_progress_1` | YES | PRIMARY KEY autoindex | `id` |
| [`peer_group_members`](#peer_group_members) | `idx_peer_members_group` | No | Explicit CREATE INDEX | `group_id` |
| [`peer_group_members`](#peer_group_members) | `idx_peer_members_student` | No | Explicit CREATE INDEX | `student_id` |
| [`peer_group_members`](#peer_group_members) | `sqlite_autoindex_peer_group_members_2` | YES | UNIQUE constraint | `group_id`, `student_id` |
| [`peer_group_members`](#peer_group_members) | `sqlite_autoindex_peer_group_members_1` | YES | PRIMARY KEY autoindex | `id` |
| [`peer_mock_scorecards`](#peer_mock_scorecards) | `idx_peer_mock_scorecards_user` | No | Explicit CREATE INDEX | `user_id` |
| [`peer_mock_scorecards`](#peer_mock_scorecards) | `sqlite_autoindex_peer_mock_scorecards_1` | YES | PRIMARY KEY autoindex | `id` |
| [`pending_email_changes`](#pending_email_changes) | `idx_pec_cancel_token` | No | Explicit CREATE INDEX | `cancel_token_hash` |
| [`pending_email_changes`](#pending_email_changes) | `idx_pec_token` | No | Explicit CREATE INDEX | `token_hash` |
| [`pending_email_changes`](#pending_email_changes) | `idx_pec_user` | No | Explicit CREATE INDEX | `user_id` |
| [`pending_email_changes`](#pending_email_changes) | `sqlite_autoindex_pending_email_changes_1` | YES | UNIQUE constraint | `token_hash` |
| [`phone_screening_progress`](#phone_screening_progress) | `sqlite_autoindex_phone_screening_progress_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`placement_activity_timeline`](#placement_activity_timeline) | `idx_placement_timeline_category` | No | Explicit CREATE INDEX | `student_id`, `category`, `event_date` |
| [`placement_activity_timeline`](#placement_activity_timeline) | `idx_placement_timeline_student` | No | Explicit CREATE INDEX | `student_id`, `event_date` |
| [`placement_activity_timeline`](#placement_activity_timeline) | `sqlite_autoindex_placement_activity_timeline_1` | YES | PRIMARY KEY autoindex | `id` |
| [`placement_applications`](#placement_applications) | `idx_placement_apps_user` | No | Explicit CREATE INDEX | `user_id` |
| [`placement_applications`](#placement_applications) | `sqlite_autoindex_placement_applications_1` | YES | PRIMARY KEY autoindex | `id` |
| [`placement_cell_batches`](#placement_cell_batches) | `idx_pcb_created_at` | No | Explicit CREATE INDEX | `created_at` |
| [`placement_cell_batches`](#placement_cell_batches) | `sqlite_autoindex_placement_cell_batches_1` | YES | PRIMARY KEY autoindex | `id` |
| [`placement_document_vault`](#placement_document_vault) | `idx_placement_doc_vault_user` | No | Explicit CREATE INDEX | `user_id` |
| [`placement_document_vault`](#placement_document_vault) | `sqlite_autoindex_placement_document_vault_1` | YES | PRIMARY KEY autoindex | `id` |
| [`placement_events`](#placement_events) | `idx_placement_events_drive` | No | Explicit CREATE INDEX | `drive_tag` |
| [`placement_qa_answers`](#placement_qa_answers) | `idx_qa_answers_question` | No | Explicit CREATE INDEX | `question_id`, `is_accepted`, `upvote_count`, `created_at` |
| [`placement_qa_answers`](#placement_qa_answers) | `sqlite_autoindex_placement_qa_answers_1` | YES | PRIMARY KEY autoindex | `id` |
| [`placement_qa_questions`](#placement_qa_questions) | `idx_qa_questions_created` | No | Explicit CREATE INDEX | `moderation_status`, `created_at` |
| [`placement_qa_questions`](#placement_qa_questions) | `idx_qa_questions_tags` | No | Explicit CREATE INDEX | `company_tag`, `round_tag`, `topic_tag` |
| [`placement_qa_questions`](#placement_qa_questions) | `idx_qa_questions_votes` | No | Explicit CREATE INDEX | `moderation_status`, `upvote_count`, `created_at` |
| [`placement_qa_questions`](#placement_qa_questions) | `sqlite_autoindex_placement_qa_questions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`placement_qa_reports`](#placement_qa_reports) | `idx_qa_reports_status` | No | Explicit CREATE INDEX | `status`, `created_at` |
| [`placement_qa_reports`](#placement_qa_reports) | `sqlite_autoindex_placement_qa_reports_2` | YES | UNIQUE constraint | `target_type`, `target_id`, `reporter_user_id` |
| [`placement_qa_reports`](#placement_qa_reports) | `sqlite_autoindex_placement_qa_reports_1` | YES | PRIMARY KEY autoindex | `id` |
| [`placement_qa_votes`](#placement_qa_votes) | `idx_qa_votes_target` | No | Explicit CREATE INDEX | `target_type`, `target_id` |
| [`placement_qa_votes`](#placement_qa_votes) | `sqlite_autoindex_placement_qa_votes_2` | YES | UNIQUE constraint | `target_type`, `target_id`, `voter_user_id` |
| [`placement_qa_votes`](#placement_qa_votes) | `sqlite_autoindex_placement_qa_votes_1` | YES | PRIMARY KEY autoindex | `id` |
| [`preparation_activity_log`](#preparation_activity_log) | `idx_prep_act_activity_type` | No | Explicit CREATE INDEX | `student_id`, `activity_type` |
| [`preparation_activity_log`](#preparation_activity_log) | `idx_prep_act_student_created` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`preparation_activity_log`](#preparation_activity_log) | `idx_prep_act_student_date` | No | Explicit CREATE INDEX | `student_id`, `activity_date` |
| [`preparation_activity_log`](#preparation_activity_log) | `idx_prep_act_student_date_desc` | No | Explicit CREATE INDEX | `student_id`, `activity_date`, `created_at` |
| [`preparation_activity_log`](#preparation_activity_log) | `sqlite_autoindex_preparation_activity_log_2` | YES | UNIQUE constraint | `student_id`, `activity_date`, `activity_type` |
| [`preparation_activity_log`](#preparation_activity_log) | `sqlite_autoindex_preparation_activity_log_1` | YES | PRIMARY KEY autoindex | `id` |
| [`preparation_calendar_events`](#preparation_calendar_events) | `idx_calendar_student_completed` | No | Explicit CREATE INDEX | `student_id`, `completed`, `event_date` |
| [`preparation_calendar_events`](#preparation_calendar_events) | `idx_calendar_student_date` | No | Explicit CREATE INDEX | `student_id`, `event_date` |
| [`preparation_calendar_events`](#preparation_calendar_events) | `sqlite_autoindex_preparation_calendar_events_1` | YES | PRIMARY KEY autoindex | `id` |
| [`preparation_goals`](#preparation_goals) | `idx_prep_goal_student_status` | No | Explicit CREATE INDEX | `student_id`, `status` |
| [`preparation_snapshots`](#preparation_snapshots) | `idx_snapshots_student` | No | Explicit CREATE INDEX | `student_id` |
| [`preparation_snapshots`](#preparation_snapshots) | `sqlite_autoindex_preparation_snapshots_1` | YES | PRIMARY KEY autoindex | `id` |
| [`public_portfolio_reports`](#public_portfolio_reports) | `idx_portfolio_reports_pid` | No | Explicit CREATE INDEX | `portfolio_id`, `created_at` |
| [`public_portfolio_reports`](#public_portfolio_reports) | `sqlite_autoindex_public_portfolio_reports_1` | YES | PRIMARY KEY autoindex | `id` |
| [`public_portfolios`](#public_portfolios) | `idx_public_portfolios_slug` | YES | Explicit CREATE UNIQUE INDEX | `slug` |
| [`public_portfolios`](#public_portfolios) | `idx_public_portfolios_student` | YES | Explicit CREATE UNIQUE INDEX | `student_id` |
| [`public_portfolios`](#public_portfolios) | `sqlite_autoindex_public_portfolios_2` | YES | UNIQUE constraint | `student_id` |
| [`public_portfolios`](#public_portfolios) | `sqlite_autoindex_public_portfolios_3` | YES | UNIQUE constraint | `slug` |
| [`public_portfolios`](#public_portfolios) | `sqlite_autoindex_public_portfolios_1` | YES | PRIMARY KEY autoindex | `id` |
| [`rate_limit_records`](#rate_limit_records) | `sqlite_autoindex_rate_limit_records_1` | YES | PRIMARY KEY autoindex | `rate_key` |
| [`reading_comfort_preferences`](#reading_comfort_preferences) | `sqlite_autoindex_reading_comfort_preferences_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`recently_viewed_jobs`](#recently_viewed_jobs) | `idx_viewed_jobs_student` | No | Explicit CREATE INDEX | `student_id`, `viewed_at` |
| [`recently_viewed_jobs`](#recently_viewed_jobs) | `sqlite_autoindex_recently_viewed_jobs_2` | YES | UNIQUE constraint | `student_id`, `job_id` |
| [`recently_viewed_jobs`](#recently_viewed_jobs) | `sqlite_autoindex_recently_viewed_jobs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`recommendation_dismissals`](#recommendation_dismissals) | `idx_rec_dismiss_student` | No | Explicit CREATE INDEX | `student_id` |
| [`recommendation_dismissals`](#recommendation_dismissals) | `idx_rec_dismiss_type` | No | Explicit CREATE INDEX | `recommendation_type` |
| [`recommendation_dismissals`](#recommendation_dismissals) | `sqlite_autoindex_recommendation_dismissals_1` | YES | UNIQUE constraint | `student_id`, `recommendation_id` |
| [`recruiter_contacts`](#recruiter_contacts) | `idx_rc_user` | No | Explicit CREATE INDEX | `user_id`, `next_followup_date` |
| [`referral_contacts`](#referral_contacts) | `idx_referral_contacts_app` | No | Explicit CREATE INDEX | `student_id`, `application_id` |
| [`referral_contacts`](#referral_contacts) | `idx_referral_contacts_followup` | No | Explicit CREATE INDEX | `student_id`, `next_follow_up_date` |
| [`referral_contacts`](#referral_contacts) | `idx_referral_contacts_owner` | No | Explicit CREATE INDEX | `student_id`, `company` |
| [`referral_contacts`](#referral_contacts) | `sqlite_autoindex_referral_contacts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`referral_outreach`](#referral_outreach) | `idx_referral_outreach_user` | No | Explicit CREATE INDEX | `user_id` |
| [`referral_outreach`](#referral_outreach) | `sqlite_autoindex_referral_outreach_1` | YES | PRIMARY KEY autoindex | `id` |
| [`request_performance_metrics`](#request_performance_metrics) | `idx_perf_bottleneck` | No | Explicit CREATE INDEX | `primary_bottleneck` |
| [`request_performance_metrics`](#request_performance_metrics) | `idx_perf_duration` | No | Explicit CREATE INDEX | `duration_ms` |
| [`request_performance_metrics`](#request_performance_metrics) | `idx_perf_endpoint` | No | Explicit CREATE INDEX | `endpoint` |
| [`request_performance_metrics`](#request_performance_metrics) | `idx_perf_is_slow` | No | Explicit CREATE INDEX | `is_slow` |
| [`request_performance_metrics`](#request_performance_metrics) | `idx_perf_timestamp` | No | Explicit CREATE INDEX | `timestamp` |
| [`request_performance_metrics`](#request_performance_metrics) | `sqlite_autoindex_request_performance_metrics_1` | YES | PRIMARY KEY autoindex | `id` |
| [`resume_tailoring_checklist_state`](#resume_tailoring_checklist_state) | `idx_tailoring_chk_analysis` | No | Explicit CREATE INDEX | `analysis_id` |
| [`resume_tailoring_checklist_state`](#resume_tailoring_checklist_state) | `sqlite_autoindex_resume_tailoring_checklist_state_2` | YES | UNIQUE constraint | `analysis_id`, `item_id` |
| [`resume_tailoring_checklist_state`](#resume_tailoring_checklist_state) | `sqlite_autoindex_resume_tailoring_checklist_state_1` | YES | PRIMARY KEY autoindex | `id` |
| [`resume_upload_fingerprints`](#resume_upload_fingerprints) | `idx_resume_fp_student_hash` | No | Explicit CREATE INDEX | `student_id`, `sha256_hash` |
| [`resume_version_custom_labels`](#resume_version_custom_labels) | `idx_rvcl_user` | No | Explicit CREATE INDEX | `user_id`, `resume_id` |
| [`resume_version_custom_labels`](#resume_version_custom_labels) | `sqlite_autoindex_resume_version_custom_labels_1` | YES | UNIQUE constraint | `user_id`, `resume_id` |
| [`resume_versions`](#resume_versions) | `idx_resume_versions_user` | No | Explicit CREATE INDEX | `user_id`, `created_at` |
| [`resume_versions`](#resume_versions) | `sqlite_autoindex_resume_versions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`roadmap_task_progress`](#roadmap_task_progress) | `sqlite_autoindex_roadmap_task_progress_1` | YES | UNIQUE constraint | `student_id`, `task_key`, `scope`, `target_role`, `company_name` |
| [`saved_internships`](#saved_internships) | `sqlite_autoindex_saved_internships_1` | YES | PRIMARY KEY autoindex | `id` |
| [`saved_job_descriptions`](#saved_job_descriptions) | `idx_saved_jd_student_company` | No | Explicit CREATE INDEX | `student_id`, `company_name` |
| [`saved_job_descriptions`](#saved_job_descriptions) | `idx_saved_jd_student_updated` | No | Explicit CREATE INDEX | `student_id`, `updated_at` |
| [`saved_job_descriptions`](#saved_job_descriptions) | `sqlite_autoindex_saved_job_descriptions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`saved_question_explanations`](#saved_question_explanations) | `idx_sqe_user_qid` | No | Explicit CREATE INDEX | `user_id`, `question_id` |
| [`saved_question_explanations`](#saved_question_explanations) | `sqlite_autoindex_saved_question_explanations_1` | YES | UNIQUE constraint | `user_id`, `question_id` |
| [`saved_scam_checks`](#saved_scam_checks) | `sqlite_autoindex_saved_scam_checks_1` | YES | PRIMARY KEY autoindex | `id` |
| [`schedule_conflict_acknowledgements`](#schedule_conflict_acknowledgements) | `idx_conflict_ack_student` | No | Explicit CREATE INDEX | `student_id` |
| [`schedule_conflict_acknowledgements`](#schedule_conflict_acknowledgements) | `sqlite_autoindex_schedule_conflict_acknowledgements_2` | YES | UNIQUE constraint | `student_id`, `conflict_key` |
| [`schedule_conflict_acknowledgements`](#schedule_conflict_acknowledgements) | `sqlite_autoindex_schedule_conflict_acknowledgements_1` | YES | PRIMARY KEY autoindex | `id` |
| [`schema_migrations`](#schema_migrations) | `sqlite_autoindex_schema_migrations_1` | YES | PRIMARY KEY autoindex | `version` |
| [`schema_version`](#schema_version) | `sqlite_autoindex_schema_version_1` | YES | PRIMARY KEY autoindex | `version` |
| [`season_rollover_audit_logs`](#season_rollover_audit_logs) | `idx_rollover_audit_created` | No | Explicit CREATE INDEX | `created_at` |
| [`season_rollover_audit_logs`](#season_rollover_audit_logs) | `sqlite_autoindex_season_rollover_audit_logs_1` | YES | PRIMARY KEY autoindex | `id` |
| [`season_rollovers`](#season_rollovers) | `idx_season_rollovers_status` | No | Explicit CREATE INDEX | `status`, `executed_at` |
| [`season_rollovers`](#season_rollovers) | `sqlite_autoindex_season_rollovers_1` | YES | PRIMARY KEY autoindex | `id` |
| [`section_feedback`](#section_feedback) | `idx_section_feedback_section_ver` | No | Explicit CREATE INDEX | `section_name`, `prompt_version` |
| [`secure_shared_reports`](#secure_shared_reports) | `idx_secure_shared_reports_student` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`secure_shared_reports`](#secure_shared_reports) | `idx_secure_shared_reports_token` | No | Explicit CREATE INDEX | `token` |
| [`secure_shared_reports`](#secure_shared_reports) | `sqlite_autoindex_secure_shared_reports_2` | YES | UNIQUE constraint | `token` |
| [`secure_shared_reports`](#secure_shared_reports) | `sqlite_autoindex_secure_shared_reports_1` | YES | PRIMARY KEY autoindex | `id` |
| [`security_activity_log`](#security_activity_log) | `sqlite_autoindex_security_activity_log_1` | YES | PRIMARY KEY autoindex | `id` |
| [`security_settings`](#security_settings) | `sqlite_autoindex_security_settings_1` | YES | PRIMARY KEY autoindex | `setting_key` |
| [`shared_preparation_plans`](#shared_preparation_plans) | `idx_shared_prep_student` | No | Explicit CREATE INDEX | `student_id`, `is_active`, `created_at` |
| [`shared_preparation_plans`](#shared_preparation_plans) | `idx_shared_prep_token` | No | Explicit CREATE INDEX | `token` |
| [`shared_preparation_plans`](#shared_preparation_plans) | `sqlite_autoindex_shared_preparation_plans_2` | YES | UNIQUE constraint | `token` |
| [`shared_preparation_plans`](#shared_preparation_plans) | `sqlite_autoindex_shared_preparation_plans_1` | YES | PRIMARY KEY autoindex | `id` |
| [`shared_report_views`](#shared_report_views) | `idx_shared_report_views_share` | No | Explicit CREATE INDEX | `share_id`, `viewed_at` |
| [`shared_reports`](#shared_reports) | `idx_shared_reports_analysis` | No | Explicit CREATE INDEX | `analysis_id`, `is_active` |
| [`shared_reports`](#shared_reports) | `idx_shared_reports_student` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`shared_reports`](#shared_reports) | `sqlite_autoindex_shared_reports_1` | YES | PRIMARY KEY autoindex | `id` |
| [`skill_quiz_attempts`](#skill_quiz_attempts) | `sqlite_autoindex_skill_quiz_attempts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`skill_verifications`](#skill_verifications) | `sqlite_autoindex_skill_verifications_2` | YES | UNIQUE constraint | `student_id`, `skill_key` |
| [`skill_verifications`](#skill_verifications) | `sqlite_autoindex_skill_verifications_1` | YES | PRIMARY KEY autoindex | `id` |
| [`soft_deleted_items`](#soft_deleted_items) | `idx_sdi_student_active` | No | Explicit CREATE INDEX | `student_id`, `restored` |
| [`soft_deleted_items`](#soft_deleted_items) | `sqlite_autoindex_soft_deleted_items_1` | YES | UNIQUE constraint | `undo_token` |
| [`star_stories`](#star_stories) | `idx_star_stories_user` | No | Explicit CREATE INDEX | `user_id` |
| [`star_stories`](#star_stories) | `sqlite_autoindex_star_stories_1` | YES | PRIMARY KEY autoindex | `id` |
| [`student_achievement_badges`](#student_achievement_badges) | `idx_student_badges_sid` | No | Explicit CREATE INDEX | `student_id` |
| [`student_achievement_badges`](#student_achievement_badges) | `sqlite_autoindex_student_achievement_badges_2` | YES | UNIQUE constraint | `student_id`, `badge_id` |
| [`student_achievement_badges`](#student_achievement_badges) | `sqlite_autoindex_student_achievement_badges_1` | YES | PRIMARY KEY autoindex | `id` |
| [`student_action_card_dismissals`](#student_action_card_dismissals) | `sqlite_autoindex_student_action_card_dismissals_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`student_batch_profiles`](#student_batch_profiles) | `idx_sbp_dept_year` | No | Explicit CREATE INDEX | `department`, `graduation_year` |
| [`student_batch_profiles`](#student_batch_profiles) | `sqlite_autoindex_student_batch_profiles_1` | YES | UNIQUE constraint | `user_id` |
| [`student_behavioural_stories`](#student_behavioural_stories) | `idx_stories_student` | No | Explicit CREATE INDEX | `student_id` |
| [`student_behavioural_stories`](#student_behavioural_stories) | `sqlite_autoindex_student_behavioural_stories_1` | YES | UNIQUE constraint | `story_id` |
| [`student_checklist_settings`](#student_checklist_settings) | `sqlite_autoindex_student_checklist_settings_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`student_coding_submissions`](#student_coding_submissions) | `idx_scs_student_problem` | No | Explicit CREATE INDEX | `student_id`, `problem_id` |
| [`student_courses`](#student_courses) | `idx_student_courses_skill` | No | Explicit CREATE INDEX | `student_id`, `target_skill` |
| [`student_courses`](#student_courses) | `idx_student_courses_student` | No | Explicit CREATE INDEX | `student_id`, `updated_at` |
| [`student_courses`](#student_courses) | `sqlite_autoindex_student_courses_1` | YES | PRIMARY KEY autoindex | `id` |
| [`student_deadline_preferences`](#student_deadline_preferences) | `sqlite_autoindex_student_deadline_preferences_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`student_hr_answers`](#student_hr_answers) | `idx_hr_answers_student` | No | Explicit CREATE INDEX | `student_id` |
| [`student_hr_answers`](#student_hr_answers) | `idx_hr_answers_student_question` | No | Explicit CREATE INDEX | `student_id`, `question_id` |
| [`student_hr_answers`](#student_hr_answers) | `sqlite_autoindex_student_hr_answers_1` | YES | UNIQUE constraint | `answer_id` |
| [`student_hr_answers`](#student_hr_answers) | `sqlite_autoindex_student_hr_answers_2` | YES | UNIQUE constraint | `student_id`, `question_id` |
| [`student_invitations`](#student_invitations) | `idx_invitations_created` | No | Explicit CREATE INDEX | `created_at` |
| [`student_invitations`](#student_invitations) | `idx_invitations_email` | No | Explicit CREATE INDEX | `email` |
| [`student_invitations`](#student_invitations) | `idx_invitations_status` | No | Explicit CREATE INDEX | `status` |
| [`student_invitations`](#student_invitations) | `idx_invitations_token` | No | Explicit CREATE INDEX | `token` |
| [`student_invitations`](#student_invitations) | `sqlite_autoindex_student_invitations_2` | YES | UNIQUE constraint | `token` |
| [`student_invitations`](#student_invitations) | `sqlite_autoindex_student_invitations_1` | YES | PRIMARY KEY autoindex | `id` |
| [`student_job_offers`](#student_job_offers) | `sqlite_autoindex_student_job_offers_1` | YES | PRIMARY KEY autoindex | `id` |
| [`student_learning_resource_progress`](#student_learning_resource_progress) | `idx_slrp_resource_id` | No | Explicit CREATE INDEX | `resource_id` |
| [`student_learning_resource_progress`](#student_learning_resource_progress) | `idx_slrp_user_id` | No | Explicit CREATE INDEX | `user_id` |
| [`student_learning_resource_progress`](#student_learning_resource_progress) | `sqlite_autoindex_student_learning_resource_progress_2` | YES | UNIQUE constraint | `user_id`, `resource_id` |
| [`student_learning_resource_progress`](#student_learning_resource_progress) | `sqlite_autoindex_student_learning_resource_progress_1` | YES | PRIMARY KEY autoindex | `id` |
| [`student_learning_resources`](#student_learning_resources) | `idx_slr_user` | No | Explicit CREATE INDEX | `user_id`, `status` |
| [`student_learning_resources`](#student_learning_resources) | `sqlite_autoindex_student_learning_resources_1` | YES | UNIQUE constraint | `user_id`, `resource_id` |
| [`student_notification_preferences`](#student_notification_preferences) | `idx_notif_pref_user` | No | Explicit CREATE INDEX | `user_id` |
| [`student_notification_preferences`](#student_notification_preferences) | `sqlite_autoindex_student_notification_preferences_1` | YES | UNIQUE constraint | `user_id`, `category` |
| [`student_outreach_drafts`](#student_outreach_drafts) | `idx_outreach_drafts_sid` | No | Explicit CREATE INDEX | `student_id`, `updated_at` |
| [`student_outreach_drafts`](#student_outreach_drafts) | `sqlite_autoindex_student_outreach_drafts_1` | YES | PRIMARY KEY autoindex | `id` |
| [`student_profiles`](#student_profiles) | `sqlite_autoindex_student_profiles_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`student_referral_codes`](#student_referral_codes) | `sqlite_autoindex_student_referral_codes_2` | YES | UNIQUE constraint | `invite_code` |
| [`student_referral_codes`](#student_referral_codes) | `sqlite_autoindex_student_referral_codes_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`student_referral_signups`](#student_referral_signups) | `idx_srs_referrer` | No | Explicit CREATE INDEX | `referrer_student_id`, `created_at` |
| [`student_referral_signups`](#student_referral_signups) | `sqlite_autoindex_student_referral_signups_2` | YES | UNIQUE constraint | `invitee_student_id` |
| [`student_referral_signups`](#student_referral_signups) | `sqlite_autoindex_student_referral_signups_1` | YES | PRIMARY KEY autoindex | `id` |
| [`student_resumes`](#student_resumes) | `idx_student_resumes_student_id` | No | Explicit CREATE INDEX | `student_id` |
| [`student_resumes`](#student_resumes) | `sqlite_autoindex_student_resumes_1` | YES | PRIMARY KEY autoindex | `id` |
| [`student_setup_checklists`](#student_setup_checklists) | `idx_ssc_student_task` | No | Explicit CREATE INDEX | `student_id`, `task_id` |
| [`student_setup_checklists`](#student_setup_checklists) | `sqlite_autoindex_student_setup_checklists_1` | YES | UNIQUE constraint | `student_id`, `task_id` |
| [`student_streaks`](#student_streaks) | `sqlite_autoindex_student_streaks_1` | YES | PRIMARY KEY autoindex | `student_id` |
| [`student_timezone_settings`](#student_timezone_settings) | `sqlite_autoindex_student_timezone_settings_1` | YES | PRIMARY KEY autoindex | `user_id` |
| [`student_weak_topic_statuses`](#student_weak_topic_statuses) | `idx_student_weak_topic_statuses` | No | Explicit CREATE INDEX | `student_id`, `topic_key` |
| [`student_weak_topic_statuses`](#student_weak_topic_statuses) | `sqlite_autoindex_student_weak_topic_statuses_2` | YES | UNIQUE constraint | `student_id`, `topic_key` |
| [`student_weak_topic_statuses`](#student_weak_topic_statuses) | `sqlite_autoindex_student_weak_topic_statuses_1` | YES | PRIMARY KEY autoindex | `id` |
| [`students`](#students) | `sqlite_autoindex_students_1` | YES | UNIQUE constraint | `roll_no` |
| [`study_sessions`](#study_sessions) | `idx_study_student_start` | No | Explicit CREATE INDEX | `student_id`, `start_time` |
| [`study_sessions`](#study_sessions) | `idx_study_student_status` | No | Explicit CREATE INDEX | `student_id`, `status` |
| [`study_sessions`](#study_sessions) | `idx_study_topic` | No | Explicit CREATE INDEX | `topic` |
| [`subject_confidence_ratings`](#subject_confidence_ratings) | `idx_scr_user` | No | Explicit CREATE INDEX | `user_id` |
| [`subject_confidence_ratings`](#subject_confidence_ratings) | `sqlite_autoindex_subject_confidence_ratings_1` | YES | UNIQUE constraint | `user_id`, `subject_key` |
| [`subject_interview_sessions`](#subject_interview_sessions) | `idx_subj_sess_student` | No | Explicit CREATE INDEX | `student_id`, `subject_slug` |
| [`subject_interview_sessions`](#subject_interview_sessions) | `sqlite_autoindex_subject_interview_sessions_1` | YES | PRIMARY KEY autoindex | `session_id` |
| [`system_status_incidents`](#system_status_incidents) | `idx_ssi_active` | No | Explicit CREATE INDEX | `is_active` |
| [`technical_self_assessments`](#technical_self_assessments) | `idx_tech_assessments_student` | No | Explicit CREATE INDEX | `student_id`, `category` |
| [`technical_self_assessments`](#technical_self_assessments) | `sqlite_autoindex_technical_self_assessments_2` | YES | UNIQUE constraint | `student_id`, `skill_name` |
| [`technical_self_assessments`](#technical_self_assessments) | `sqlite_autoindex_technical_self_assessments_1` | YES | PRIMARY KEY autoindex | `id` |
| [`terms_acceptances`](#terms_acceptances) | `idx_terms_acceptances_user_version` | No | Explicit CREATE INDEX | `user_id`, `terms_version`, `accepted_at` |
| [`terms_acceptances`](#terms_acceptances) | `sqlite_autoindex_terms_acceptances_1` | YES | PRIMARY KEY autoindex | `id` |
| [`timed_gd_sessions`](#timed_gd_sessions) | `idx_tgd_user` | No | Explicit CREATE INDEX | `user_id` |
| [`unsuitable_question_flags`](#unsuitable_question_flags) | `sqlite_autoindex_unsuitable_question_flags_1` | YES | PRIMARY KEY autoindex | `id` |
| [`user_ai_quota_overrides`](#user_ai_quota_overrides) | `idx_quota_override_user` | No | Explicit CREATE INDEX | `user_id` |
| [`user_ai_quota_overrides`](#user_ai_quota_overrides) | `sqlite_autoindex_user_ai_quota_overrides_2` | YES | UNIQUE constraint | `user_id`, `operation` |
| [`user_ai_quota_overrides`](#user_ai_quota_overrides) | `sqlite_autoindex_user_ai_quota_overrides_1` | YES | PRIMARY KEY autoindex | `id` |
| [`user_calendar_feed_tokens`](#user_calendar_feed_tokens) | `idx_cal_feed_token_hash` | No | Explicit CREATE INDEX | `token_hash` |
| [`user_calendar_feed_tokens`](#user_calendar_feed_tokens) | `idx_cal_feed_user` | No | Explicit CREATE INDEX | `user_id` |
| [`user_calendar_feed_tokens`](#user_calendar_feed_tokens) | `sqlite_autoindex_user_calendar_feed_tokens_2` | YES | UNIQUE constraint | `user_id` |
| [`user_calendar_feed_tokens`](#user_calendar_feed_tokens) | `sqlite_autoindex_user_calendar_feed_tokens_3` | YES | UNIQUE constraint | `token_hash` |
| [`user_calendar_feed_tokens`](#user_calendar_feed_tokens) | `sqlite_autoindex_user_calendar_feed_tokens_1` | YES | PRIMARY KEY autoindex | `id` |
| [`user_company_watchlist`](#user_company_watchlist) | `idx_watchlist_company` | No | Explicit CREATE INDEX | `company_id` |
| [`user_company_watchlist`](#user_company_watchlist) | `idx_watchlist_company_name` | No | Explicit CREATE INDEX | `company_name` |
| [`user_company_watchlist`](#user_company_watchlist) | `idx_watchlist_student` | No | Explicit CREATE INDEX | `student_id`, `followed_at` |
| [`user_company_watchlist`](#user_company_watchlist) | `sqlite_autoindex_user_company_watchlist_1` | YES | UNIQUE constraint | `student_id`, `company_id` |
| [`user_feedback`](#user_feedback) | `idx_user_feedback_student` | No | Explicit CREATE INDEX | `student_id`, `created_at` |
| [`user_feedback`](#user_feedback) | `sqlite_autoindex_user_feedback_1` | YES | PRIMARY KEY autoindex | `id` |
| [`user_notification_states`](#user_notification_states) | `sqlite_autoindex_user_notification_states_2` | YES | UNIQUE constraint | `user_id`, `notification_id` |
| [`user_notification_states`](#user_notification_states) | `sqlite_autoindex_user_notification_states_1` | YES | PRIMARY KEY autoindex | `id` |
| [`user_push_preferences`](#user_push_preferences) | `sqlite_autoindex_user_push_preferences_1` | YES | PRIMARY KEY autoindex | `user_id` |
| [`users`](#users) | `idx_users_created_at` | No | Explicit CREATE INDEX | `created_at` |
| [`users`](#users) | `idx_users_email` | No | Explicit CREATE INDEX | `email` |
| [`users`](#users) | `idx_users_google_sub` | YES | Explicit CREATE UNIQUE INDEX | `google_sub` |
| [`users`](#users) | `sqlite_autoindex_users_2` | YES | UNIQUE constraint | `email` |
| [`users`](#users) | `sqlite_autoindex_users_1` | YES | PRIMARY KEY autoindex | `id` |
| [`vocabulary_submissions`](#vocabulary_submissions) | `idx_vocab_submissions_status_kind` | No | Explicit CREATE INDEX | `status`, `kind`, `created_at` |
| [`vocabulary_submissions`](#vocabulary_submissions) | `sqlite_autoindex_vocabulary_submissions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`voice_interview_submissions`](#voice_interview_submissions) | `idx_vis_user_sess` | No | Explicit CREATE INDEX | `user_id`, `session_id` |
| [`web_push_dispatch_log`](#web_push_dispatch_log) | `sqlite_autoindex_web_push_dispatch_log_2` | YES | UNIQUE constraint | `user_id`, `reminder_id` |
| [`web_push_dispatch_log`](#web_push_dispatch_log) | `sqlite_autoindex_web_push_dispatch_log_1` | YES | PRIMARY KEY autoindex | `id` |
| [`web_push_subscriptions`](#web_push_subscriptions) | `idx_push_subs_user` | No | Explicit CREATE INDEX | `user_id` |
| [`web_push_subscriptions`](#web_push_subscriptions) | `sqlite_autoindex_web_push_subscriptions_2` | YES | UNIQUE constraint | `endpoint` |
| [`web_push_subscriptions`](#web_push_subscriptions) | `sqlite_autoindex_web_push_subscriptions_1` | YES | PRIMARY KEY autoindex | `id` |
| [`weekly_email_preferences`](#weekly_email_preferences) | `sqlite_autoindex_weekly_email_preferences_1` | YES | PRIMARY KEY autoindex | `user_id` |
| [`weekly_prep_goals`](#weekly_prep_goals) | `sqlite_autoindex_weekly_prep_goals_1` | YES | PRIMARY KEY autoindex | `user_id` |
| [`weekly_study_blocks`](#weekly_study_blocks) | `idx_weekly_study_user` | No | Explicit CREATE INDEX | `user_id`, `day_index`, `start_time` |
| [`weekly_study_blocks`](#weekly_study_blocks) | `sqlite_autoindex_weekly_study_blocks_1` | YES | PRIMARY KEY autoindex | `id` |
| [`weekly_summary_logs`](#weekly_summary_logs) | `idx_wsl_user` | No | Explicit CREATE INDEX | `user_id`, `week_label` |

## Tables Index

- [`_mig023_ai_analysis_feedback_reports`](#_mig023_ai_analysis_feedback_reports) *(contains sensitive/personal data)*
- [`_mig023_app_round_reflections`](#_mig023_app_round_reflections) *(contains sensitive/personal data)*
- [`_mig023_app_timeline`](#_mig023_app_timeline) *(contains sensitive/personal data)*
- [`_mig023_application_rounds`](#_mig023_application_rounds) *(contains sensitive/personal data)*
- [`_mig023_interview_answers`](#_mig023_interview_answers) *(contains sensitive/personal data)*
- [`_mig023_interview_session_state`](#_mig023_interview_session_state) *(contains sensitive/personal data)*
- [`_mig023_referral_contacts`](#_mig023_referral_contacts) *(contains sensitive/personal data)*
- [`account_lockouts`](#account_lockouts)
- [`account_recovery_codes`](#account_recovery_codes) *(contains sensitive/personal data)*
- [`admin_invitation_audit_logs`](#admin_invitation_audit_logs) *(contains sensitive/personal data)*
- [`admin_user_audit_logs`](#admin_user_audit_logs) *(contains sensitive/personal data)*
- [`ai_analysis_feedback_reports`](#ai_analysis_feedback_reports) *(contains sensitive/personal data)*
- [`ai_call_metrics`](#ai_call_metrics)
- [`ai_quota_audit_logs`](#ai_quota_audit_logs) *(contains sensitive/personal data)*
- [`analyses`](#analyses) *(contains sensitive/personal data)*
- [`analysis_annotations`](#analysis_annotations) *(contains sensitive/personal data)*
- [`analysis_cache`](#analysis_cache) *(contains sensitive/personal data)*
- [`analysis_hash_cache`](#analysis_hash_cache) *(contains sensitive/personal data)*
- [`analysis_records`](#analysis_records) *(contains sensitive/personal data)*
- [`analysis_reproducibility_records`](#analysis_reproducibility_records) *(contains sensitive/personal data)*
- [`analysis_section_feedback`](#analysis_section_feedback) *(contains sensitive/personal data)*
- [`analysis_version_metadata`](#analysis_version_metadata) *(contains sensitive/personal data)*
- [`announcement_audit_logs`](#announcement_audit_logs) *(contains sensitive/personal data)*
- [`announcement_dismissals`](#announcement_dismissals) *(contains sensitive/personal data)*
- [`announcement_webhook_channels`](#announcement_webhook_channels) *(contains sensitive/personal data)*
- [`announcement_webhook_deliveries`](#announcement_webhook_deliveries)
- [`announcements`](#announcements) *(contains sensitive/personal data)*
- [`api_retry_records`](#api_retry_records) *(contains sensitive/personal data)*
- [`application_deadline_reminders`](#application_deadline_reminders) *(contains sensitive/personal data)*
- [`application_error_logs`](#application_error_logs) *(contains sensitive/personal data)*
- [`application_offer_decision_notes`](#application_offer_decision_notes) *(contains sensitive/personal data)*
- [`application_round_reflections`](#application_round_reflections) *(contains sensitive/personal data)*
- [`application_rounds`](#application_rounds) *(contains sensitive/personal data)*
- [`application_stage_history`](#application_stage_history) *(contains sensitive/personal data)*
- [`aptitude_attempts`](#aptitude_attempts) *(contains sensitive/personal data)*
- [`async_analysis_tasks`](#async_analysis_tasks) *(contains sensitive/personal data)*
- [`auth_sessions`](#auth_sessions) *(contains sensitive/personal data)*
- [`batch_comparisons`](#batch_comparisons) *(contains sensitive/personal data)*
- [`bookmarked_coding_questions`](#bookmarked_coding_questions) *(contains sensitive/personal data)*
- [`bookmarked_interview_questions`](#bookmarked_interview_questions) *(contains sensitive/personal data)*
- [`bulk_application_action_logs`](#bulk_application_action_logs) *(contains sensitive/personal data)*
- [`campus_interview_experiences`](#campus_interview_experiences) *(contains sensitive/personal data)*
- [`career_preferences`](#career_preferences) *(contains sensitive/personal data)*
- [`changelog_user_state`](#changelog_user_state) *(contains sensitive/personal data)*
- [`coding_bookmark_folders`](#coding_bookmark_folders) *(contains sensitive/personal data)*
- [`coding_profile_handles`](#coding_profile_handles) *(contains sensitive/personal data)*
- [`coding_spaced_repetition`](#coding_spaced_repetition) *(contains sensitive/personal data)*
- [`coding_submissions`](#coding_submissions) *(contains sensitive/personal data)*
- [`cohort_benchmarks`](#cohort_benchmarks) *(contains sensitive/personal data)*
- [`company_change_events`](#company_change_events)
- [`company_eligibility_rules`](#company_eligibility_rules) *(contains sensitive/personal data)*
- [`company_import_audit_logs`](#company_import_audit_logs) *(contains sensitive/personal data)*
- [`company_ppt_notes`](#company_ppt_notes) *(contains sensitive/personal data)*
- [`company_preparation_checklists`](#company_preparation_checklists) *(contains sensitive/personal data)*
- [`company_profile_suggestions`](#company_profile_suggestions) *(contains sensitive/personal data)*
- [`company_profiles`](#company_profiles) *(contains sensitive/personal data)*
- [`cs_flashcard_progress`](#cs_flashcard_progress) *(contains sensitive/personal data)*
- [`csp_violation_summaries`](#csp_violation_summaries)
- [`custom_question_packs`](#custom_question_packs) *(contains sensitive/personal data)*
- [`custom_topic_practice_sessions`](#custom_topic_practice_sessions) *(contains sensitive/personal data)*
- [`daily_placement_prep_tasks`](#daily_placement_prep_tasks) *(contains sensitive/personal data)*
- [`daily_prep_checkins`](#daily_prep_checkins) *(contains sensitive/personal data)*
- [`daily_question_submissions`](#daily_question_submissions) *(contains sensitive/personal data)*
- [`daily_user_ai_usage`](#daily_user_ai_usage) *(contains sensitive/personal data)*
- [`demo_accounts`](#demo_accounts) *(contains sensitive/personal data)*
- [`deprecated_api_metrics`](#deprecated_api_metrics) *(contains sensitive/personal data)*
- [`drive_day_checklists`](#drive_day_checklists) *(contains sensitive/personal data)*
- [`drive_logistics_plans`](#drive_logistics_plans) *(contains sensitive/personal data)*
- [`drives`](#drives)
- [`dsa_topic_progress`](#dsa_topic_progress) *(contains sensitive/personal data)*
- [`email_notification_preferences`](#email_notification_preferences) *(contains sensitive/personal data)*
- [`email_verification_tokens`](#email_verification_tokens) *(contains sensitive/personal data)*
- [`email_writing_attempts`](#email_writing_attempts) *(contains sensitive/personal data)*
- [`experience_moderation_logs`](#experience_moderation_logs) *(contains sensitive/personal data)*
- [`explanation_feedback`](#explanation_feedback) *(contains sensitive/personal data)*
- [`extempore_attempts`](#extempore_attempts) *(contains sensitive/personal data)*
- [`faculty_interventions`](#faculty_interventions) *(contains sensitive/personal data)*
- [`failed_login_attempts`](#failed_login_attempts) *(contains sensitive/personal data)*
- [`feature_flag_audit_logs`](#feature_flag_audit_logs) *(contains sensitive/personal data)*
- [`feature_flags`](#feature_flags)
- [`feature_usage_daily`](#feature_usage_daily)
- [`feature_usage_settings`](#feature_usage_settings)
- [`gd_practice_attempts`](#gd_practice_attempts) *(contains sensitive/personal data)*
- [`gd_practice_sessions`](#gd_practice_sessions)
- [`gemini_api_logs`](#gemini_api_logs)
- [`hackathon_achievements`](#hackathon_achievements) *(contains sensitive/personal data)*
- [`in_app_notifications`](#in_app_notifications) *(contains sensitive/personal data)*
- [`inactive_account_warnings`](#inactive_account_warnings) *(contains sensitive/personal data)*
- [`interview_answers`](#interview_answers) *(contains sensitive/personal data)*
- [`interview_communication_feedback`](#interview_communication_feedback) *(contains sensitive/personal data)*
- [`interview_experience_helpful_votes`](#interview_experience_helpful_votes) *(contains sensitive/personal data)*
- [`interview_experiences`](#interview_experiences) *(contains sensitive/personal data)*
- [`interview_flashcard_reviews`](#interview_flashcard_reviews) *(contains sensitive/personal data)*
- [`interview_flashcards`](#interview_flashcards) *(contains sensitive/personal data)*
- [`interview_preparation_notes`](#interview_preparation_notes) *(contains sensitive/personal data)*
- [`interview_recovery_sessions`](#interview_recovery_sessions) *(contains sensitive/personal data)*
- [`interview_session_state`](#interview_session_state) *(contains sensitive/personal data)*
- [`interviews`](#interviews) *(contains sensitive/personal data)*
- [`job_application_activity_timeline`](#job_application_activity_timeline) *(contains sensitive/personal data)*
- [`job_application_contacts`](#job_application_contacts) *(contains sensitive/personal data)*
- [`job_applications`](#job_applications) *(contains sensitive/personal data)*
- [`mock_assessment_attempts`](#mock_assessment_attempts) *(contains sensitive/personal data)*
- [`mock_interview_scorecards`](#mock_interview_scorecards) *(contains sensitive/personal data)*
- [`multi_role_comparisons`](#multi_role_comparisons) *(contains sensitive/personal data)*
- [`notification_delivery_logs`](#notification_delivery_logs) *(contains sensitive/personal data)*
- [`onboarding_milestones`](#onboarding_milestones) *(contains sensitive/personal data)*
- [`open_source_checklist_progress`](#open_source_checklist_progress) *(contains sensitive/personal data)*
- [`output_prediction_attempts`](#output_prediction_attempts) *(contains sensitive/personal data)*
- [`password_reset_tokens`](#password_reset_tokens) *(contains sensitive/personal data)*
- [`peer_accountability_groups`](#peer_accountability_groups) *(contains sensitive/personal data)*
- [`peer_feedback_requests`](#peer_feedback_requests) *(contains sensitive/personal data)*
- [`peer_feedback_submissions`](#peer_feedback_submissions) *(contains sensitive/personal data)*
- [`peer_group_goals`](#peer_group_goals) *(contains sensitive/personal data)*
- [`peer_group_member_progress`](#peer_group_member_progress) *(contains sensitive/personal data)*
- [`peer_group_members`](#peer_group_members) *(contains sensitive/personal data)*
- [`peer_mock_scorecards`](#peer_mock_scorecards) *(contains sensitive/personal data)*
- [`pending_email_changes`](#pending_email_changes) *(contains sensitive/personal data)*
- [`phone_screening_progress`](#phone_screening_progress) *(contains sensitive/personal data)*
- [`placement_activity_timeline`](#placement_activity_timeline) *(contains sensitive/personal data)*
- [`placement_applications`](#placement_applications) *(contains sensitive/personal data)*
- [`placement_cell_batches`](#placement_cell_batches)
- [`placement_document_vault`](#placement_document_vault) *(contains sensitive/personal data)*
- [`placement_events`](#placement_events)
- [`placement_qa_answers`](#placement_qa_answers) *(contains sensitive/personal data)*
- [`placement_qa_questions`](#placement_qa_questions) *(contains sensitive/personal data)*
- [`placement_qa_reports`](#placement_qa_reports) *(contains sensitive/personal data)*
- [`placement_qa_votes`](#placement_qa_votes) *(contains sensitive/personal data)*
- [`preparation_activity_log`](#preparation_activity_log) *(contains sensitive/personal data)*
- [`preparation_calendar_events`](#preparation_calendar_events) *(contains sensitive/personal data)*
- [`preparation_goals`](#preparation_goals) *(contains sensitive/personal data)*
- [`preparation_snapshots`](#preparation_snapshots) *(contains sensitive/personal data)*
- [`public_portfolio_reports`](#public_portfolio_reports)
- [`public_portfolios`](#public_portfolios) *(contains sensitive/personal data)*
- [`rate_limit_records`](#rate_limit_records)
- [`reading_comfort_preferences`](#reading_comfort_preferences) *(contains sensitive/personal data)*
- [`recently_viewed_jobs`](#recently_viewed_jobs) *(contains sensitive/personal data)*
- [`recommendation_dismissals`](#recommendation_dismissals) *(contains sensitive/personal data)*
- [`recruiter_contacts`](#recruiter_contacts) *(contains sensitive/personal data)*
- [`referral_contacts`](#referral_contacts) *(contains sensitive/personal data)*
- [`referral_outreach`](#referral_outreach) *(contains sensitive/personal data)*
- [`request_performance_metrics`](#request_performance_metrics)
- [`resume_tailoring_checklist_state`](#resume_tailoring_checklist_state) *(contains sensitive/personal data)*
- [`resume_upload_fingerprints`](#resume_upload_fingerprints) *(contains sensitive/personal data)*
- [`resume_version_custom_labels`](#resume_version_custom_labels) *(contains sensitive/personal data)*
- [`resume_versions`](#resume_versions) *(contains sensitive/personal data)*
- [`roadmap_task_progress`](#roadmap_task_progress) *(contains sensitive/personal data)*
- [`saved_internships`](#saved_internships) *(contains sensitive/personal data)*
- [`saved_job_descriptions`](#saved_job_descriptions) *(contains sensitive/personal data)*
- [`saved_question_explanations`](#saved_question_explanations) *(contains sensitive/personal data)*
- [`saved_scam_checks`](#saved_scam_checks) *(contains sensitive/personal data)*
- [`schedule_conflict_acknowledgements`](#schedule_conflict_acknowledgements) *(contains sensitive/personal data)*
- [`schema_migrations`](#schema_migrations)
- [`schema_version`](#schema_version)
- [`season_rollover_audit_logs`](#season_rollover_audit_logs) *(contains sensitive/personal data)*
- [`season_rollovers`](#season_rollovers)
- [`section_feedback`](#section_feedback)
- [`secure_shared_reports`](#secure_shared_reports) *(contains sensitive/personal data)*
- [`security_activity_log`](#security_activity_log) *(contains sensitive/personal data)*
- [`security_settings`](#security_settings)
- [`shared_preparation_plans`](#shared_preparation_plans) *(contains sensitive/personal data)*
- [`shared_report_views`](#shared_report_views) *(contains sensitive/personal data)*
- [`shared_reports`](#shared_reports) *(contains sensitive/personal data)*
- [`skill_quiz_attempts`](#skill_quiz_attempts) *(contains sensitive/personal data)*
- [`skill_verifications`](#skill_verifications) *(contains sensitive/personal data)*
- [`soft_deleted_items`](#soft_deleted_items) *(contains sensitive/personal data)*
- [`star_stories`](#star_stories) *(contains sensitive/personal data)*
- [`student_achievement_badges`](#student_achievement_badges) *(contains sensitive/personal data)*
- [`student_action_card_dismissals`](#student_action_card_dismissals) *(contains sensitive/personal data)*
- [`student_batch_profiles`](#student_batch_profiles) *(contains sensitive/personal data)*
- [`student_behavioural_stories`](#student_behavioural_stories) *(contains sensitive/personal data)*
- [`student_checklist_settings`](#student_checklist_settings) *(contains sensitive/personal data)*
- [`student_coding_submissions`](#student_coding_submissions) *(contains sensitive/personal data)*
- [`student_courses`](#student_courses) *(contains sensitive/personal data)*
- [`student_deadline_preferences`](#student_deadline_preferences) *(contains sensitive/personal data)*
- [`student_hr_answers`](#student_hr_answers) *(contains sensitive/personal data)*
- [`student_invitations`](#student_invitations) *(contains sensitive/personal data)*
- [`student_job_offers`](#student_job_offers) *(contains sensitive/personal data)*
- [`student_learning_resource_progress`](#student_learning_resource_progress) *(contains sensitive/personal data)*
- [`student_learning_resources`](#student_learning_resources) *(contains sensitive/personal data)*
- [`student_notification_preferences`](#student_notification_preferences) *(contains sensitive/personal data)*
- [`student_outreach_drafts`](#student_outreach_drafts) *(contains sensitive/personal data)*
- [`student_profiles`](#student_profiles) *(contains sensitive/personal data)*
- [`student_referral_codes`](#student_referral_codes) *(contains sensitive/personal data)*
- [`student_referral_signups`](#student_referral_signups) *(contains sensitive/personal data)*
- [`student_resumes`](#student_resumes) *(contains sensitive/personal data)*
- [`student_setup_checklists`](#student_setup_checklists) *(contains sensitive/personal data)*
- [`student_streaks`](#student_streaks) *(contains sensitive/personal data)*
- [`student_timezone_settings`](#student_timezone_settings) *(contains sensitive/personal data)*
- [`student_weak_topic_statuses`](#student_weak_topic_statuses) *(contains sensitive/personal data)*
- [`students`](#students) *(contains sensitive/personal data)*
- [`study_sessions`](#study_sessions) *(contains sensitive/personal data)*
- [`subject_confidence_history`](#subject_confidence_history) *(contains sensitive/personal data)*
- [`subject_confidence_ratings`](#subject_confidence_ratings) *(contains sensitive/personal data)*
- [`subject_interview_sessions`](#subject_interview_sessions) *(contains sensitive/personal data)*
- [`system_status_incidents`](#system_status_incidents)
- [`technical_self_assessments`](#technical_self_assessments) *(contains sensitive/personal data)*
- [`terms_acceptances`](#terms_acceptances) *(contains sensitive/personal data)*
- [`timed_gd_sessions`](#timed_gd_sessions) *(contains sensitive/personal data)*
- [`unsuitable_question_flags`](#unsuitable_question_flags) *(contains sensitive/personal data)*
- [`user_ai_quota_overrides`](#user_ai_quota_overrides) *(contains sensitive/personal data)*
- [`user_calendar_feed_tokens`](#user_calendar_feed_tokens) *(contains sensitive/personal data)*
- [`user_company_watchlist`](#user_company_watchlist) *(contains sensitive/personal data)*
- [`user_feedback`](#user_feedback) *(contains sensitive/personal data)*
- [`user_notification_states`](#user_notification_states) *(contains sensitive/personal data)*
- [`user_push_preferences`](#user_push_preferences) *(contains sensitive/personal data)*
- [`users`](#users) *(contains sensitive/personal data)*
- [`vocabulary_submissions`](#vocabulary_submissions) *(contains sensitive/personal data)*
- [`voice_interview_submissions`](#voice_interview_submissions) *(contains sensitive/personal data)*
- [`web_push_dispatch_log`](#web_push_dispatch_log) *(contains sensitive/personal data)*
- [`web_push_subscriptions`](#web_push_subscriptions) *(contains sensitive/personal data)*
- [`weekly_email_preferences`](#weekly_email_preferences) *(contains sensitive/personal data)*
- [`weekly_prep_goals`](#weekly_prep_goals) *(contains sensitive/personal data)*
- [`weekly_study_blocks`](#weekly_study_blocks) *(contains sensitive/personal data)*
- [`weekly_summary_logs`](#weekly_summary_logs) *(contains sensitive/personal data)*

## _mig023_ai_analysis_feedback_reports

Stores `_mig023_ai_analysis_feedback_reports` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `report_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `_mig023_ai_analysis_feedback_reports`. |
| `analysis_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> analyses.id` | NO | — |  | No | — | References `analyses.id`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `_mig023_ai_analysis_feedback_reports`. |
| `field_affected` | `TEXT` | `NOT NULL, DEFAULT 'general'` | NO | `'general'` |  | No | — | `field_affected` field stored on `_mig023_ai_analysis_feedback_reports`. |
| `claim_detail` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `claim_detail` field stored on `_mig023_ai_analysis_feedback_reports`. |
| `proposed_correction` | `TEXT` | — | YES | — |  | No | — | `proposed_correction` field stored on `_mig023_ai_analysis_feedback_reports`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'pending'` | NO | `'pending'` |  | No | — | `status` field stored on `_mig023_ai_analysis_feedback_reports`. |
| `admin_notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `resolved_at` | `TIMESTAMP` | — | YES | — |  | No | — | `resolved_at` field stored on `_mig023_ai_analysis_feedback_reports`. |

- **Foreign Keys:** `analysis_id` -> `analyses(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `sqlite_autoindex__mig023_ai_analysis_feedback_reports_1` (report_id; UNIQUE pk)

## _mig023_app_round_reflections

Stores `_mig023_app_round_reflections` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `_mig023_app_round_reflections`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `application_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> job_applications.id` | NO | — |  | No | — | References `job_applications.id`. |
| `round_id` | `TEXT` | `NOT NULL, UNIQUE, FOREIGN KEY -> application_rounds.id` | NO | — |  | No | — | References `application_rounds.id`. |
| `round_name` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `round_name` field stored on `_mig023_app_round_reflections`. |
| `company_name` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `company_name` field stored on `_mig023_app_round_reflections`. |
| `role_title` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `role_title` field stored on `_mig023_app_round_reflections`. |
| `went_well` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `went_well` field stored on `_mig023_app_round_reflections`. |
| `what_was_hard` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `what_was_hard` field stored on `_mig023_app_round_reflections`. |
| `topics_to_revise_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `topics_to_revise_json` field stored on `_mig023_app_round_reflections`. |
| `confidence_rating` | `INTEGER` | `NOT NULL, DEFAULT 3` | NO | `3` |  | No | — | `confidence_rating` field stored on `_mig023_app_round_reflections`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `round_id` -> `application_rounds(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE); `application_id` -> `job_applications(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `sqlite_autoindex__mig023_app_round_reflections_2` (round_id; UNIQUE u); `sqlite_autoindex__mig023_app_round_reflections_1` (id; UNIQUE pk)

## _mig023_app_timeline

Stores `_mig023_app_timeline` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `_mig023_app_timeline`. |
| `application_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> job_applications.id` | NO | — |  | No | — | References `job_applications.id`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `event_type` | `TEXT` | `NOT NULL, DEFAULT 'status_change'` | NO | `'status_change'` |  | No | — | `event_type` field stored on `_mig023_app_timeline`. |
| `previous_status` | `TEXT` | — | YES | — |  | No | — | `previous_status` field stored on `_mig023_app_timeline`. |
| `new_status` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `new_status` field stored on `_mig023_app_timeline`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `application_id` -> `job_applications(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `sqlite_autoindex__mig023_app_timeline_1` (id; UNIQUE pk)

## _mig023_application_rounds

Stores `_mig023_application_rounds` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `_mig023_application_rounds`. |
| `application_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> job_applications.id` | NO | — |  | No | — | References `job_applications.id`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `round_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `round_name` field stored on `_mig023_application_rounds`. |
| `round_number` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `round_number` field stored on `_mig023_application_rounds`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'scheduled'` | NO | `'scheduled'` |  | No | — | `status` field stored on `_mig023_application_rounds`. |
| `completed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `completed_at` field stored on `_mig023_application_rounds`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `application_id` -> `job_applications(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `sqlite_autoindex__mig023_application_rounds_1` (id; UNIQUE pk)

## _mig023_interview_answers

Stores `_mig023_interview_answers` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `_mig023_interview_answers`. |
| `session_id` | `TEXT` | `NOT NULL, UNIQUE (session_id, question_index), FOREIGN KEY -> interviews.id` | NO | — |  | No | — | References `interviews.id`. |
| `analysis_id` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `analysis_id` field stored on `_mig023_interview_answers`. |
| `question_index` | `INTEGER` | `NOT NULL, UNIQUE (session_id, question_index)` | NO | — |  | No | — | `question_index` field stored on `_mig023_interview_answers`. |
| `question_text` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `question_text` field stored on `_mig023_interview_answers`. |
| `question_type` | `TEXT` | `NOT NULL, DEFAULT 'Technical'` | NO | `'Technical'` |  | No | — | `question_type` field stored on `_mig023_interview_answers`. |
| `answer_text` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `score` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `score` field stored on `_mig023_interview_answers`. |
| `technical_accuracy` | `REAL` | — | YES | — |  | No | — | `technical_accuracy` field stored on `_mig023_interview_answers`. |
| `communication_score` | `REAL` | — | YES | — |  | No | — | `communication_score` field stored on `_mig023_interview_answers`. |
| `confidence_score` | `REAL` | — | YES | — |  | No | — | `confidence_score` field stored on `_mig023_interview_answers`. |
| `verbal_clarity_score` | `REAL` | — | YES | — |  | No | — | `verbal_clarity_score` field stored on `_mig023_interview_answers`. |
| `evaluation_json` | `TEXT` | `NOT NULL, DEFAULT '{}'` | NO | `'{}'` |  | No | — | `evaluation_json` field stored on `_mig023_interview_answers`. |
| `attempt_number` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `attempt_number` field stored on `_mig023_interview_answers`. |
| `submitted_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `_mig023_interview_answers`. |

- **Foreign Keys:** `session_id` -> `interviews(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `sqlite_autoindex__mig023_interview_answers_1` (session_id, question_index; UNIQUE u)

## _mig023_interview_session_state

Stores `_mig023_interview_session_state` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `session_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `_mig023_interview_session_state`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> analyses.id` | NO | — |  | No | — | References `analyses.id`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'In Progress'` | NO | `'In Progress'` |  | No | — | `status` field stored on `_mig023_interview_session_state`. |
| `current_question_index` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `current_question_index` field stored on `_mig023_interview_session_state`. |
| `total_questions` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_questions` field stored on `_mig023_interview_session_state`. |
| `saved_draft_answer` | `TEXT` | — | YES | — |  | No | — | `saved_draft_answer` field stored on `_mig023_interview_session_state`. |
| `last_paused_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_paused_at` field stored on `_mig023_interview_session_state`. |
| `last_resumed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_resumed_at` field stored on `_mig023_interview_session_state`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `analysis_id` -> `analyses(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `sqlite_autoindex__mig023_interview_session_state_1` (session_id; UNIQUE pk)

## _mig023_referral_contacts

Stores `_mig023_referral_contacts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `_mig023_referral_contacts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `name` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `role` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `role` field stored on `_mig023_referral_contacts`. |
| `company` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company` field stored on `_mig023_referral_contacts`. |
| `source` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `source` field stored on `_mig023_referral_contacts`. |
| `contact_link` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `contact_link` field stored on `_mig023_referral_contacts`. |
| `outreach_status` | `TEXT` | `NOT NULL, DEFAULT 'planned'` | NO | `'planned'` |  | No | — | `outreach_status` field stored on `_mig023_referral_contacts`. |
| `next_follow_up_date` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `next_follow_up_date` field stored on `_mig023_referral_contacts`. |
| `application_id` | `TEXT` | `FOREIGN KEY -> job_applications.id` | YES | — |  | No | — | References `job_applications.id`. |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `application_id` -> `job_applications(id)` (ON UPDATE NO ACTION, ON DELETE SET NULL)
- **Indexes:** `sqlite_autoindex__mig023_referral_contacts_1` (id; UNIQUE pk)

## account_lockouts

Stores `account_lockouts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `identifier` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `account_lockouts`. |
| `locked_until` | `REAL` | `NOT NULL` | NO | — |  | No | — | `locked_until` field stored on `account_lockouts`. |
| `created_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `notified_at` | `REAL` | — | YES | — |  | No | — | `notified_at` field stored on `account_lockouts`. |

- **Foreign Keys:** None
- **Indexes:** `idx_account_lockouts_until` (locked_until; c); `sqlite_autoindex_account_lockouts_1` (identifier; UNIQUE pk)

## account_recovery_codes

Hashed one-time 2FA recovery codes stored per user account.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `account_recovery_codes`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `code_hash` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Credentials) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Cryptographic credential or authentication secret. |
| `salt` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `salt` field stored on `account_recovery_codes`. |
| `is_consumed` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_consumed` field stored on `account_recovery_codes`. |
| `consumed_at` | `DATETIME` | — | YES | — |  | No | — | `consumed_at` field stored on `account_recovery_codes`. |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `generation_batch_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `generation_batch_id` field stored on `account_recovery_codes`. |

- **Foreign Keys:** None
- **Indexes:** `idx_arc_user_batch` (user_id, generation_batch_id, is_consumed; c)

## admin_invitation_audit_logs

Stores `admin_invitation_audit_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `admin_invitation_audit_logs`. |
| `admin_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `admin_id` field stored on `admin_invitation_audit_logs`. |
| `action` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `target_email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `invitation_id` | `TEXT` | — | YES | — |  | No | — | `invitation_id` field stored on `admin_invitation_audit_logs`. |
| `details` | `TEXT` | — | YES | — |  | No | — | `details` field stored on `admin_invitation_audit_logs`. |
| `ip_address` | `TEXT` | — | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_audit_logs_action` (action; c); `sqlite_autoindex_admin_invitation_audit_logs_1` (id; UNIQUE pk)

## admin_user_audit_logs

Stores `admin_user_audit_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `admin_user_audit_logs`. |
| `admin_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `admin_id` field stored on `admin_user_audit_logs`. |
| `action` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `target_user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `target_email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `details` | `TEXT` | — | YES | — |  | No | — | `details` field stored on `admin_user_audit_logs`. |
| `ip_address` | `TEXT` | — | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_admin_user_audit_action` (action; c); `idx_admin_user_audit_created` (created_at; c); `idx_admin_user_audit_target` (target_user_id; c); `sqlite_autoindex_admin_user_audit_logs_1` (id; UNIQUE pk)

## ai_analysis_feedback_reports

Stores `ai_analysis_feedback_reports` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `report_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `ai_analysis_feedback_reports`. |
| `analysis_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> analyses.id` | NO | — |  | No | — | References `analyses.id`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `ai_analysis_feedback_reports`. |
| `field_affected` | `TEXT` | `NOT NULL, DEFAULT 'general'` | NO | `'general'` |  | No | — | `field_affected` field stored on `ai_analysis_feedback_reports`. |
| `claim_detail` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `claim_detail` field stored on `ai_analysis_feedback_reports`. |
| `proposed_correction` | `TEXT` | — | YES | — |  | No | — | `proposed_correction` field stored on `ai_analysis_feedback_reports`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'pending'` | NO | `'pending'` |  | No | — | `status` field stored on `ai_analysis_feedback_reports`. |
| `admin_notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `resolved_at` | `TIMESTAMP` | — | YES | — |  | No | — | `resolved_at` field stored on `ai_analysis_feedback_reports`. |

- **Foreign Keys:** `analysis_id` -> `analyses(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_ai_fb_analysis` (analysis_id; c); `idx_ai_fb_status` (status; c); `idx_ai_fb_student` (student_id; c); `sqlite_autoindex_ai_analysis_feedback_reports_1` (report_id; UNIQUE pk)

## ai_call_metrics

Privacy-safe operational telemetry for AI invocations (latency, tokens, error codes; zero prompts or content).

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `ai_call_metrics`. |
| `timestamp` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `feature` | `TEXT` | `NOT NULL, DEFAULT 'analysis'` | NO | `'analysis'` |  | No | — | `feature` field stored on `ai_call_metrics`. |
| `model` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `model` field stored on `ai_call_metrics`. |
| `latency_ms` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `latency_ms` field stored on `ai_call_metrics`. |
| `token_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `token_count` field stored on `ai_call_metrics`. |
| `prompt_tokens` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `prompt_tokens` field stored on `ai_call_metrics`. |
| `candidate_tokens` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `candidate_tokens` field stored on `ai_call_metrics`. |
| `success` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `success` field stored on `ai_call_metrics`. |
| `error_type` | `TEXT` | — | YES | — |  | No | — | `error_type` field stored on `ai_call_metrics`. |
| `agent_name` | `TEXT` | `NOT NULL, DEFAULT 'general'` | NO | `'general'` |  | No | — | `agent_name` field stored on `ai_call_metrics`. |
| `outcome` | `TEXT` | `NOT NULL, DEFAULT 'success'` | NO | `'success'` |  | No | — | `outcome` field stored on `ai_call_metrics`. |

- **Foreign Keys:** None
- **Indexes:** `idx_ai_metrics_agent` (agent_name; c); `idx_ai_metrics_error` (error_type; c); `idx_ai_metrics_feature` (feature; c); `idx_ai_metrics_outcome` (outcome; c); `idx_ai_metrics_success` (success; c); `idx_ai_metrics_timestamp` (timestamp; c); `sqlite_autoindex_ai_call_metrics_1` (id; UNIQUE pk)

## ai_quota_audit_logs

Stores `ai_quota_audit_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `ai_quota_audit_logs`. |
| `admin_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `admin_id` field stored on `ai_quota_audit_logs`. |
| `action` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `target_user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `operation` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `operation` field stored on `ai_quota_audit_logs`. |
| `details` | `TEXT` | — | YES | — |  | No | — | `details` field stored on `ai_quota_audit_logs`. |
| `previous_value` | `TEXT` | — | YES | — |  | No | — | `previous_value` field stored on `ai_quota_audit_logs`. |
| `new_value` | `TEXT` | — | YES | — |  | No | — | `new_value` field stored on `ai_quota_audit_logs`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_quota_audit_created` (created_at; c); `idx_quota_audit_target` (target_user_id; c); `sqlite_autoindex_ai_quota_audit_logs_1` (id; UNIQUE pk)

## analyses

Stored resume evaluation runs, ATS scores, extracted resume text, job descriptions, and AI guidance payloads.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `analyses`. |
| `resume_filename` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `analyses`. |
| `job_description` | `TEXT` | — | YES | — |  | No | — | `job_description` field stored on `analyses`. |
| `results_json` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Data) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Structured evaluation JSON including extracted resume text (encrypted when key configured). |
| `student_id` | `TEXT` | `DEFAULT 'default_student'` | YES | `'default_student'` |  | **Yes** (Account Identifier) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating saved analyses. |
| `version_number` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `version_number` field stored on `analyses`. |
| `target_role` | `TEXT` | `DEFAULT 'Software Engineer'` | YES | `'Software Engineer'` |  | **Yes** (Academic & Career Profile) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `stored_resume_id` | `TEXT` | — | YES | — |  | No | — | `stored_resume_id` field stored on `analyses`. |
| `stored_resume_label` | `TEXT` | — | YES | — |  | No | — | `stored_resume_label` field stored on `analyses`. |
| `is_demo` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_demo` field stored on `analyses`. |
| `target_company` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Academic & Career Profile) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `confidence_level` | `TEXT` | `DEFAULT 'medium'` | YES | `'medium'` |  | No | — | `confidence_level` field stored on `analyses`. |
| `is_archived` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_archived` field stored on `analyses`. |

- **Foreign Keys:** None
- **Indexes:** `idx_analyses_created_at` (created_at; c); `idx_analyses_student_company` (student_id, company_name, created_at; c); `idx_analyses_student_created` (student_id, created_at; c); `idx_analyses_student_version` (student_id, version_number; c); `sqlite_autoindex_analyses_1` (id; UNIQUE pk)

## analysis_annotations

Stores `analysis_annotations` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `analysis_annotations`. |
| `analysis_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `analysis_id` field stored on `analysis_annotations`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `annotation_type` | `TEXT` | `NOT NULL, DEFAULT 'note'` | NO | `'note'` |  | No | — | `annotation_type` field stored on `analysis_annotations`. |
| `section` | `TEXT` | `NOT NULL, DEFAULT 'General'` | NO | `'General'` |  | No | — | `section` field stored on `analysis_annotations`. |
| `content` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `content` field stored on `analysis_annotations`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_analysis_annotations_owner` (student_id, analysis_id, updated_at; c); `sqlite_autoindex_analysis_annotations_1` (id; UNIQUE pk)
- **Table Checks:** `CHECK(annotation_type IN ('note', 'highlight'))`

## analysis_cache

Stores `analysis_cache` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `input_hash` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | No | — | Primary key for `analysis_cache`. |
| `student_id` | `TEXT` | `PRIMARY KEY, NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> analyses.id` | NO | — |  | No | — | References `analyses.id`. |
| `created_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `expires_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `analysis_cache`. |

- **Foreign Keys:** `analysis_id` -> `analyses(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_analysis_cache_expires` (expires_at; c); `idx_analysis_cache_hash` (input_hash; c); `sqlite_autoindex_analysis_cache_1` (input_hash, student_id; UNIQUE pk)

## analysis_hash_cache

Stores `analysis_hash_cache` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `cache_key` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `analysis_hash_cache`. |
| `input_hash` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `input_hash` field stored on `analysis_hash_cache`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `analysis_id` field stored on `analysis_hash_cache`. |
| `prompt_version` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `prompt_version` field stored on `analysis_hash_cache`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `expires_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `analysis_hash_cache`. |

- **Foreign Keys:** None
- **Indexes:** `idx_analysis_hash_lookup` (input_hash, student_id, prompt_version; c); `sqlite_autoindex_analysis_hash_cache_1` (cache_key; UNIQUE pk)

## analysis_records

Stores `analysis_records` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `analysis_records`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `ats_score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `ats_score` field stored on `analysis_records`. |
| `payload_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `payload_json` field stored on `analysis_records`. |
| `updated_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_analysis_records_1` (id; UNIQUE pk)

## analysis_reproducibility_records

Stores `analysis_reproducibility_records` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `analysis_reproducibility_records`. |
| `analysis_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `analysis_id` field stored on `analysis_reproducibility_records`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `input_fingerprint` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `input_fingerprint` field stored on `analysis_reproducibility_records`. |
| `config_fingerprint` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `config_fingerprint` field stored on `analysis_reproducibility_records`. |
| `model_identifier` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `model_identifier` field stored on `analysis_reproducibility_records`. |
| `temperature` | `REAL` | `NOT NULL` | NO | — |  | No | — | `temperature` field stored on `analysis_reproducibility_records`. |
| `seed` | `INTEGER` | — | YES | — |  | No | — | `seed` field stored on `analysis_reproducibility_records`. |
| `summary_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `summary_json` field stored on `analysis_reproducibility_records`. |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_arr_analysis_id` (analysis_id; c); `idx_arr_input_fp` (student_id, input_fingerprint; c)

## analysis_section_feedback

Stores `analysis_section_feedback` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `analysis_section_feedback`. |
| `analysis_id` | `TEXT` | `NOT NULL, UNIQUE (analysis_id, user_id, section)` | NO | — |  | No | — | `analysis_id` field stored on `analysis_section_feedback`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (analysis_id, user_id, section)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `section` | `TEXT` | `NOT NULL, UNIQUE (analysis_id, user_id, section)` | NO | — |  | No | — | `section` field stored on `analysis_section_feedback`. |
| `rating` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `rating` field stored on `analysis_section_feedback`. |
| `comment` | `TEXT` | — | YES | — |  | No | — | `comment` field stored on `analysis_section_feedback`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_section_feedback_analysis` (analysis_id; c); `idx_section_feedback_section` (section; c); `sqlite_autoindex_analysis_section_feedback_1` (analysis_id, user_id, section; UNIQUE u)

## analysis_version_metadata

Stores `analysis_version_metadata` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `analysis_version_metadata`. |
| `analysis_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `analysis_id` field stored on `analysis_version_metadata`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `model_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `model_name` field stored on `analysis_version_metadata`. |
| `model_version` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `model_version` field stored on `analysis_version_metadata`. |
| `prompt_version` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `prompt_version` field stored on `analysis_version_metadata`. |
| `prompt_fingerprint` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `prompt_fingerprint` field stored on `analysis_version_metadata`. |
| `execution_mode` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `execution_mode` field stored on `analysis_version_metadata`. |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_avm_analysis_id` (analysis_id; c)

## announcement_audit_logs

Stores `announcement_audit_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `announcement_audit_logs`. |
| `announcement_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `announcement_id` field stored on `announcement_audit_logs`. |
| `admin_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `admin_id` field stored on `announcement_audit_logs`. |
| `action` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `details` | `TEXT` | — | YES | — |  | No | — | `details` field stored on `announcement_audit_logs`. |
| `ip_address` | `TEXT` | — | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_announcement_audit_admin` (admin_id; c); `idx_announcement_audit_ann` (announcement_id; c); `idx_announcement_audit_created` (created_at; c); `sqlite_autoindex_announcement_audit_logs_1` (id; UNIQUE pk)

## announcement_dismissals

Stores `announcement_dismissals` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `announcement_dismissals`. |
| `announcement_id` | `TEXT` | `NOT NULL, UNIQUE (announcement_id, user_id), FOREIGN KEY -> announcements.id` | NO | — |  | No | — | References `announcements.id`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (announcement_id, user_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `dismissed_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `dismissed_at` field stored on `announcement_dismissals`. |

- **Foreign Keys:** `announcement_id` -> `announcements(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_announcement_dismissals_announcement` (announcement_id; c); `idx_announcement_dismissals_user` (user_id; c); `sqlite_autoindex_announcement_dismissals_2` (announcement_id, user_id; UNIQUE u); `sqlite_autoindex_announcement_dismissals_1` (id; UNIQUE pk)

## announcement_webhook_channels

Admin-configured Slack or Discord webhook destinations stored encrypted at rest with masked display URLs.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `announcement_webhook_channels`. |
| `channel_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `channel_type` field stored on `announcement_webhook_channels`. |
| `channel_label` | `TEXT` | `NOT NULL, DEFAULT 'Announcements'` | NO | `'Announcements'` |  | No | — | `channel_label` field stored on `announcement_webhook_channels`. |
| `webhook_url_encrypted` | `TEXT` | `NOT NULL` | NO | — |  | No | — | Authenticated-encrypted Slack/Discord webhook URL secret (never returned in full after saving). |
| `masked_url` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `masked_url` field stored on `announcement_webhook_channels`. |
| `enabled` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `enabled` field stored on `announcement_webhook_channels`. |
| `updated_by` | `TEXT` | `NOT NULL, DEFAULT 'admin'` | NO | `'admin'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Administrator identifier that last configured the announcement webhook channel. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_announcement_webhook_channels_1` (id; UNIQUE pk)

## announcement_webhook_deliveries

Idempotent webhook delivery attempts, retry counts, HTTP statuses, and sanitized failure logs per announcement.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `announcement_webhook_deliveries`. |
| `announcement_id` | `TEXT` | `NOT NULL, UNIQUE (channel_id, announcement_id)` | NO | — |  | No | — | `announcement_id` field stored on `announcement_webhook_deliveries`. |
| `channel_id` | `TEXT` | `NOT NULL, UNIQUE (channel_id, announcement_id)` | NO | — |  | No | — | `channel_id` field stored on `announcement_webhook_deliveries`. |
| `channel_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `channel_type` field stored on `announcement_webhook_deliveries`. |
| `is_test` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_test` field stored on `announcement_webhook_deliveries`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'pending'` | NO | `'pending'` |  | No | — | `status` field stored on `announcement_webhook_deliveries`. |
| `attempt_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `attempt_count` field stored on `announcement_webhook_deliveries`. |
| `http_status` | `INTEGER` | — | YES | — |  | No | — | `http_status` field stored on `announcement_webhook_deliveries`. |
| `error_message` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `error_message` field stored on `announcement_webhook_deliveries`. |
| `last_attempt_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_attempt_at` field stored on `announcement_webhook_deliveries`. |
| `delivered_at` | `TIMESTAMP` | — | YES | — |  | No | — | `delivered_at` field stored on `announcement_webhook_deliveries`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_wh_deliveries_created` (created_at; c); `idx_wh_deliveries_status` (status, last_attempt_at; c); `sqlite_autoindex_announcement_webhook_deliveries_2` (channel_id, announcement_id; UNIQUE u); `sqlite_autoindex_announcement_webhook_deliveries_1` (id; UNIQUE pk)

## announcements

Stores `announcements` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `announcements`. |
| `text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `text` field stored on `announcements`. |
| `severity` | `TEXT` | `NOT NULL, DEFAULT 'info'` | NO | `'info'` |  | No | — | `severity` field stored on `announcements`. |
| `start_time` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `start_time` field stored on `announcements`. |
| `end_time` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `end_time` field stored on `announcements`. |
| `link_url` | `TEXT` | — | YES | — |  | No | — | `link_url` field stored on `announcements`. |
| `link_label` | `TEXT` | — | YES | — |  | No | — | `link_label` field stored on `announcements`. |
| `is_active` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `is_active` field stored on `announcements`. |
| `created_by` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `target_grad_years` | `TEXT` | — | YES | — |  | No | — | `target_grad_years` field stored on `announcements`. |
| `target_branches` | `TEXT` | — | YES | — |  | No | — | `target_branches` field stored on `announcements`. |
| `archived_at` | `TEXT` | — | YES | — |  | No | — | `archived_at` field stored on `announcements`. |
| `archived_season` | `TEXT` | — | YES | — |  | No | — | `archived_season` field stored on `announcements`. |
| `rollover_id` | `TEXT` | — | YES | — |  | No | — | `rollover_id` field stored on `announcements`. |

- **Foreign Keys:** None
- **Indexes:** `idx_announcements_created` (created_at; c); `idx_announcements_window` (is_active, start_time, end_time; c); `sqlite_autoindex_announcements_1` (id; UNIQUE pk)

## api_retry_records

Stores `api_retry_records` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `api_retry_records`. |
| `user_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `operation_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `operation_type` field stored on `api_retry_records`. |
| `endpoint` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `endpoint` field stored on `api_retry_records`. |
| `http_method` | `TEXT` | `NOT NULL, DEFAULT 'POST'` | NO | `'POST'` |  | No | — | `http_method` field stored on `api_retry_records`. |
| `payload_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `payload_json` field stored on `api_retry_records`. |
| `idempotency_key` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | No | — | `idempotency_key` field stored on `api_retry_records`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'failed'` | NO | `'failed'` |  | No | — | `status` field stored on `api_retry_records`. |
| `error_message` | `TEXT` | — | YES | — |  | No | — | `error_message` field stored on `api_retry_records`. |
| `retry_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `retry_count` field stored on `api_retry_records`. |
| `max_retries` | `INTEGER` | `NOT NULL, DEFAULT 3` | NO | `3` |  | No | — | `max_retries` field stored on `api_retry_records`. |
| `last_response_json` | `TEXT` | — | YES | — |  | No | — | `last_response_json` field stored on `api_retry_records`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `expires_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `api_retry_records`. |

- **Foreign Keys:** None
- **Indexes:** `idx_api_retry_records_expires` (expires_at; c); `idx_api_retry_records_idempotency` (idempotency_key; c); `idx_api_retry_records_user` (user_id, status; c); `sqlite_autoindex_api_retry_records_2` (idempotency_key; UNIQUE u); `sqlite_autoindex_api_retry_records_1` (id; UNIQUE pk)

## application_deadline_reminders

Stores `application_deadline_reminders` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `application_deadline_reminders`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, source_id, deadline_date)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `source_type` | `TEXT` | `NOT NULL, DEFAULT 'job_application'` | NO | `'job_application'` |  | No | — | `source_type` field stored on `application_deadline_reminders`. |
| `source_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, source_id, deadline_date)` | NO | — |  | No | — | `source_id` field stored on `application_deadline_reminders`. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `application_deadline_reminders`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `application_deadline_reminders`. |
| `deadline_date` | `TEXT` | `NOT NULL, UNIQUE (student_id, source_id, deadline_date)` | NO | — |  | No | — | `deadline_date` field stored on `application_deadline_reminders`. |
| `urgency_level` | `TEXT` | `NOT NULL, DEFAULT 'upcoming'` | NO | `'upcoming'` |  | No | — | `urgency_level` field stored on `application_deadline_reminders`. |
| `is_acknowledged` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_acknowledged` field stored on `application_deadline_reminders`. |
| `notification_dispatched_at` | `TIMESTAMP` | — | YES | — |  | No | — | `notification_dispatched_at` field stored on `application_deadline_reminders`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `archived_at` | `TEXT` | — | YES | — |  | No | — | `archived_at` field stored on `application_deadline_reminders`. |
| `archived_season` | `TEXT` | — | YES | — |  | No | — | `archived_season` field stored on `application_deadline_reminders`. |
| `rollover_id` | `TEXT` | — | YES | — |  | No | — | `rollover_id` field stored on `application_deadline_reminders`. |

- **Foreign Keys:** None
- **Indexes:** `idx_reminders_date` (deadline_date; c); `idx_reminders_student` (student_id, is_acknowledged; c); `sqlite_autoindex_application_deadline_reminders_2` (student_id, source_id, deadline_date; UNIQUE u); `sqlite_autoindex_application_deadline_reminders_1` (id; UNIQUE pk)

## application_error_logs

Stores `application_error_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `reference_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `application_error_logs`. |
| `error_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `error_type` field stored on `application_error_logs`. |
| `error_message` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `error_message` field stored on `application_error_logs`. |
| `sanitized_traceback` | `TEXT` | — | YES | — |  | No | — | `sanitized_traceback` field stored on `application_error_logs`. |
| `endpoint` | `TEXT` | — | YES | — |  | No | — | `endpoint` field stored on `application_error_logs`. |
| `http_method` | `TEXT` | — | YES | — |  | No | — | `http_method` field stored on `application_error_logs`. |
| `status_code` | `INTEGER` | `NOT NULL, DEFAULT 500` | NO | `500` |  | No | — | `status_code` field stored on `application_error_logs`. |
| `user_id` | `TEXT` | — | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `request_id` | `TEXT` | — | YES | — |  | No | — | `request_id` field stored on `application_error_logs`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_err_ref_created` (created_at; c); `idx_err_ref_user` (user_id; c); `sqlite_autoindex_application_error_logs_1` (reference_id; UNIQUE pk)

## application_offer_decision_notes

Stores `application_offer_decision_notes` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `application_offer_decision_notes`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `application_id` | `INTEGER` | — | YES | — |  | No | — | `application_id` field stored on `application_offer_decision_notes`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `application_offer_decision_notes`. |
| `role_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_title` field stored on `application_offer_decision_notes`. |
| `ctc_lpa` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | **Yes** (Financial / Offer Compensation) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| `work_location` | `TEXT` | `DEFAULT 'Hybrid / Remote'` | YES | `'Hybrid / Remote'` |  | No | — | `work_location` field stored on `application_offer_decision_notes`. |
| `bond_terms` | `TEXT` | `DEFAULT 'None'` | YES | `'None'` |  | No | — | `bond_terms` field stored on `application_offer_decision_notes`. |
| `bond_duration_months` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `bond_duration_months` field stored on `application_offer_decision_notes`. |
| `probation_period_months` | `INTEGER` | `DEFAULT 3` | YES | `3` |  | No | — | `probation_period_months` field stored on `application_offer_decision_notes`. |
| `travel_required_pct` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `travel_required_pct` field stored on `application_offer_decision_notes`. |
| `growth_potential_rating` | `INTEGER` | `DEFAULT 3` | YES | `3` |  | No | — | `growth_potential_rating` field stored on `application_offer_decision_notes`. |
| `work_life_balance_rating` | `INTEGER` | `DEFAULT 3` | YES | `3` |  | No | — | `work_life_balance_rating` field stored on `application_offer_decision_notes`. |
| `culture_and_team_notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `concerns_and_risks` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `concerns_and_risks` field stored on `application_offer_decision_notes`. |
| `hr_contact_info` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Telephone number or direct contact information supplied by user. |
| `offer_deadline` | `TEXT` | — | YES | — |  | No | — | `offer_deadline` field stored on `application_offer_decision_notes`. |
| `joining_date` | `TEXT` | — | YES | — |  | No | — | `joining_date` field stored on `application_offer_decision_notes`. |
| `decision_status` | `TEXT` | `DEFAULT 'under_review'` | YES | `'under_review'` |  | No | — | `decision_status` field stored on `application_offer_decision_notes`. |
| `decision_rationale` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `decision_rationale` field stored on `application_offer_decision_notes`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_aodn_user` (user_id; c)

## application_round_reflections

Stores `application_round_reflections` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `application_round_reflections`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `application_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> job_applications.id` | NO | — |  | No | — | References `job_applications.id`. |
| `round_id` | `TEXT` | `NOT NULL, UNIQUE, FOREIGN KEY -> application_rounds.id` | NO | — |  | No | — | References `application_rounds.id`. |
| `round_name` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `round_name` field stored on `application_round_reflections`. |
| `company_name` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `company_name` field stored on `application_round_reflections`. |
| `role_title` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `role_title` field stored on `application_round_reflections`. |
| `went_well` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `went_well` field stored on `application_round_reflections`. |
| `what_was_hard` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `what_was_hard` field stored on `application_round_reflections`. |
| `topics_to_revise_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `topics_to_revise_json` field stored on `application_round_reflections`. |
| `confidence_rating` | `INTEGER` | `NOT NULL, DEFAULT 3` | NO | `3` |  | No | — | `confidence_rating` field stored on `application_round_reflections`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `round_id` -> `application_rounds(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE); `application_id` -> `job_applications(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_reflections_app_student` (application_id, student_id; c); `idx_reflections_student_created` (student_id, updated_at; c); `sqlite_autoindex_application_round_reflections_2` (round_id; UNIQUE u); `sqlite_autoindex_application_round_reflections_1` (id; UNIQUE pk)

## application_rounds

Stores `application_rounds` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `application_rounds`. |
| `application_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> job_applications.id` | NO | — |  | No | — | References `job_applications.id`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `round_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `round_name` field stored on `application_rounds`. |
| `round_number` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `round_number` field stored on `application_rounds`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'scheduled'` | NO | `'scheduled'` |  | No | — | `status` field stored on `application_rounds`. |
| `completed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `completed_at` field stored on `application_rounds`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `application_id` -> `job_applications(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_app_rounds_app_student` (application_id, student_id, round_number; c); `sqlite_autoindex_application_rounds_1` (id; UNIQUE pk)

## application_stage_history

Stores `application_stage_history` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `application_stage_history`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `application_id` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `application_id` field stored on `application_stage_history`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `application_stage_history`. |
| `job_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `job_title` field stored on `application_stage_history`. |
| `from_stage` | `TEXT` | — | YES | — |  | No | — | `from_stage` field stored on `application_stage_history`. |
| `to_stage` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `to_stage` field stored on `application_stage_history`. |
| `notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `transitioned_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `transitioned_at` field stored on `application_stage_history`. |

- **Foreign Keys:** None
- **Indexes:** `idx_ash_user_app` (user_id, application_id; c)

## aptitude_attempts

Stores `aptitude_attempts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `aptitude_attempts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `test_category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `test_category` field stored on `aptitude_attempts`. |
| `total_questions` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `total_questions` field stored on `aptitude_attempts`. |
| `correct_count` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `correct_count` field stored on `aptitude_attempts`. |
| `score_percentage` | `REAL` | `NOT NULL` | NO | — |  | No | — | `score_percentage` field stored on `aptitude_attempts`. |
| `time_taken_seconds` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `time_taken_seconds` field stored on `aptitude_attempts`. |
| `time_limit_seconds` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `time_limit_seconds` field stored on `aptitude_attempts`. |
| `timed_out` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `timed_out` field stored on `aptitude_attempts`. |
| `topic_accuracy_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic_accuracy_json` field stored on `aptitude_attempts`. |
| `weak_topics_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `weak_topics_json` field stored on `aptitude_attempts`. |
| `results_json` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_aptitude_student` (student_id, created_at; c); `sqlite_autoindex_aptitude_attempts_1` (id; UNIQUE pk)

## async_analysis_tasks

Stores `async_analysis_tasks` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `task_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `async_analysis_tasks`. |
| `student_id` | `TEXT` | — | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | — | YES | — |  | No | — | `company_name` field stored on `async_analysis_tasks`. |
| `resume_filename` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `status` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `status` field stored on `async_analysis_tasks`. |
| `progress` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `progress` field stored on `async_analysis_tasks`. |
| `current_step` | `TEXT` | — | YES | — |  | No | — | `current_step` field stored on `async_analysis_tasks`. |
| `current_step_name` | `TEXT` | — | YES | — |  | No | — | `current_step_name` field stored on `async_analysis_tasks`. |
| `completed_steps_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `completed_steps_json` field stored on `async_analysis_tasks`. |
| `failed_step` | `TEXT` | — | YES | — |  | No | — | `failed_step` field stored on `async_analysis_tasks`. |
| `analysis_id` | `TEXT` | — | YES | — |  | No | — | `analysis_id` field stored on `async_analysis_tasks`. |
| `redirect_url` | `TEXT` | — | YES | — |  | No | — | `redirect_url` field stored on `async_analysis_tasks`. |
| `error_message` | `TEXT` | — | YES | — |  | No | — | `error_message` field stored on `async_analysis_tasks`. |
| `completed_sections_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `completed_sections_json` field stored on `async_analysis_tasks`. |
| `milestones_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `milestones_json` field stored on `async_analysis_tasks`. |
| `created_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_async_analysis_tasks_1` (task_id; UNIQUE pk)

## auth_sessions

Server-side active login session registry with hashed opaque tokens, client labels, and revocation status.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `auth_sessions`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `token_hash` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `client_label` | `TEXT` | `NOT NULL, DEFAULT 'Web browser'` | NO | `'Web browser'` |  | **Yes** (Device Metadata) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Client browser or device metadata. |
| `created_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `last_seen_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | `last_seen_at` field stored on `auth_sessions`. |
| `revoked_at` | `REAL` | — | YES | — |  | No | — | `revoked_at` field stored on `auth_sessions`. |

- **Foreign Keys:** None
- **Indexes:** `idx_auth_sessions_active` (user_id, revoked_at, last_seen_at; c); `idx_auth_sessions_user` (user_id, last_seen_at; c); `sqlite_autoindex_auth_sessions_2` (token_hash; UNIQUE u); `sqlite_autoindex_auth_sessions_1` (id; UNIQUE pk)

## batch_comparisons

Stores `batch_comparisons` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `batch_comparisons`. |
| `student_id` | `TEXT` | `DEFAULT 'default_student'` | YES | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resume_filename` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `companies_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `companies_json` field stored on `batch_comparisons`. |
| `results_json` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_batch_comparisons_created` (created_at; c); `sqlite_autoindex_batch_comparisons_1` (id; UNIQUE pk)

## bookmarked_coding_questions

Stores `bookmarked_coding_questions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `bookmarked_coding_questions`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, problem_id), DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `problem_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, problem_id)` | NO | — |  | No | — | `problem_id` field stored on `bookmarked_coding_questions`. |
| `problem_data` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `problem_data` field stored on `bookmarked_coding_questions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `folder_id` | `TEXT` | — | YES | — |  | No | — | `folder_id` field stored on `bookmarked_coding_questions`. |

- **Foreign Keys:** None
- **Indexes:** `idx_bm_folder` (student_id, folder_id; c); `sqlite_autoindex_bookmarked_coding_questions_2` (student_id, problem_id; UNIQUE u); `sqlite_autoindex_bookmarked_coding_questions_1` (id; UNIQUE pk)

## bookmarked_interview_questions

Stores `bookmarked_interview_questions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `bookmarked_interview_questions`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, question_id), DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, question_id)` | NO | — |  | No | — | `question_id` field stored on `bookmarked_interview_questions`. |
| `question_text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_text` field stored on `bookmarked_interview_questions`. |
| `category` | `TEXT` | `NOT NULL, DEFAULT 'Technical'` | NO | `'Technical'` |  | No | — | `category` field stored on `bookmarked_interview_questions`. |
| `company_name` | `TEXT` | `NOT NULL, DEFAULT 'General'` | NO | `'General'` |  | No | — | `company_name` field stored on `bookmarked_interview_questions`. |
| `notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `metadata_json` | `TEXT` | `DEFAULT '{}'` | YES | `'{}'` |  | No | — | `metadata_json` field stored on `bookmarked_interview_questions`. |
| `is_practiced` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_practiced` field stored on `bookmarked_interview_questions`. |
| `last_practiced_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_practiced_at` field stored on `bookmarked_interview_questions`. |
| `practice_answer` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `practice_answer` field stored on `bookmarked_interview_questions`. |
| `practice_evaluation_json` | `TEXT` | `DEFAULT '{}'` | YES | `'{}'` |  | No | — | `practice_evaluation_json` field stored on `bookmarked_interview_questions`. |
| `last_score` | `REAL` | — | YES | — |  | No | — | `last_score` field stored on `bookmarked_interview_questions`. |
| `good_score_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `good_score_count` field stored on `bookmarked_interview_questions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_interview_bookmarks_practiced` (student_id, is_practiced, created_at; c); `idx_interview_bookmarks_student` (student_id, category, created_at; c); `sqlite_autoindex_bookmarked_interview_questions_2` (student_id, question_id; UNIQUE u); `sqlite_autoindex_bookmarked_interview_questions_1` (id; UNIQUE pk)

## bulk_application_action_logs

Stores `bulk_application_action_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `bulk_application_action_logs`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `action_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `action_type` field stored on `bulk_application_action_logs`. |
| `affected_count` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `affected_count` field stored on `bulk_application_action_logs`. |
| `target_ids` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `target_ids` field stored on `bulk_application_action_logs`. |
| `details` | `TEXT` | `DEFAULT '{}'` | YES | `'{}'` |  | No | — | `details` field stored on `bulk_application_action_logs`. |
| `executed_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `executed_at` field stored on `bulk_application_action_logs`. |

- **Foreign Keys:** None
- **Indexes:** `idx_baal_user` (user_id; c)

## campus_interview_experiences

Stores `campus_interview_experiences` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `campus_interview_experiences`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `campus_interview_experiences`. |
| `role_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_title` field stored on `campus_interview_experiences`. |
| `drive_year` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `drive_year` field stored on `campus_interview_experiences`. |
| `difficulty` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `difficulty` field stored on `campus_interview_experiences`. |
| `verdict` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `verdict` field stored on `campus_interview_experiences`. |
| `ctc_lpa` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `ctc_lpa` field stored on `campus_interview_experiences`. |
| `rounds_summary` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `rounds_summary` field stored on `campus_interview_experiences`. |
| `questions_json` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `prep_tips` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `prep_tips` field stored on `campus_interview_experiences`. |
| `contributor_alias` | `TEXT` | `NOT NULL, DEFAULT 'Anonymous Candidate'` | NO | `'Anonymous Candidate'` |  | No | — | `contributor_alias` field stored on `campus_interview_experiences`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_campus_exp_company` (company_name; c); `idx_campus_exp_verdict` (verdict; c); `sqlite_autoindex_campus_interview_experiences_1` (id; UNIQUE pk)

## career_preferences

Stores `career_preferences` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `target_roles` | `TEXT` | — | YES | — |  | No | — | `target_roles` field stored on `career_preferences`. |
| `target_companies` | `TEXT` | — | YES | — |  | No | — | `target_companies` field stored on `career_preferences`. |
| `preferred_locations` | `TEXT` | — | YES | — |  | No | — | `preferred_locations` field stored on `career_preferences`. |
| `preferred_work_modes` | `TEXT` | — | YES | — |  | No | — | `preferred_work_modes` field stored on `career_preferences`. |
| `preferred_role_types` | `TEXT` | — | YES | — |  | No | — | `preferred_role_types` field stored on `career_preferences`. |
| `expected_salary_min` | `REAL` | `DEFAULT 0` | YES | `0` |  | **Yes** (Financial / Offer Compensation) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| `preferred_industries` | `TEXT` | — | YES | — |  | No | — | `preferred_industries` field stored on `career_preferences`. |
| `primary_skills` | `TEXT` | — | YES | — |  | No | — | `primary_skills` field stored on `career_preferences`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_career_preferences_1` (student_id; UNIQUE pk)

## changelog_user_state

Stores `changelog_user_state` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `last_seen_entry_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `last_seen_entry_id` field stored on `changelog_user_state`. |
| `seen_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `seen_at` field stored on `changelog_user_state`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_changelog_user_state_1` (user_id; UNIQUE pk)

## coding_bookmark_folders

Stores `coding_bookmark_folders` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `coding_bookmark_folders`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, name), DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `name` | `TEXT` | `NOT NULL, UNIQUE (student_id, name)` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `description` | `TEXT` | — | YES | — |  | No | — | `description` field stored on `coding_bookmark_folders`. |
| `color_hex` | `TEXT` | `NOT NULL, DEFAULT '#3b82f6'` | NO | `'#3b82f6'` |  | No | — | `color_hex` field stored on `coding_bookmark_folders`. |
| `icon_name` | `TEXT` | `NOT NULL, DEFAULT 'fa-folder'` | NO | `'fa-folder'` |  | No | — | `icon_name` field stored on `coding_bookmark_folders`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_folder_student` (student_id; c); `sqlite_autoindex_coding_bookmark_folders_2` (student_id, name; UNIQUE u); `sqlite_autoindex_coding_bookmark_folders_1` (id; UNIQUE pk)

## coding_profile_handles

Stores `coding_profile_handles` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `leetcode_username` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `codeforces_username` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_coding_profile_handles_1` (student_id; UNIQUE pk)

## coding_spaced_repetition

Stores `coding_spaced_repetition` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `coding_spaced_repetition`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, problem_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `problem_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, problem_id)` | NO | — |  | No | — | `problem_id` field stored on `coding_spaced_repetition`. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `coding_spaced_repetition`. |
| `topic` | `TEXT` | `DEFAULT 'Data Structures'` | YES | `'Data Structures'` |  | No | — | `topic` field stored on `coding_spaced_repetition`. |
| `difficulty` | `TEXT` | `DEFAULT 'Medium'` | YES | `'Medium'` |  | No | — | `difficulty` field stored on `coding_spaced_repetition`. |
| `repetition_level` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `repetition_level` field stored on `coding_spaced_repetition`. |
| `interval_days` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `interval_days` field stored on `coding_spaced_repetition`. |
| `ease_factor` | `REAL` | `DEFAULT 2.5` | YES | `2.5` |  | No | — | `ease_factor` field stored on `coding_spaced_repetition`. |
| `last_reviewed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_reviewed_at` field stored on `coding_spaced_repetition`. |
| `next_review_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `next_review_at` field stored on `coding_spaced_repetition`. |
| `status` | `TEXT` | `DEFAULT 'active'` | YES | `'active'` |  | No | — | `status` field stored on `coding_spaced_repetition`. |
| `review_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `review_count` field stored on `coding_spaced_repetition`. |
| `history_log` | `TEXT` | `DEFAULT '[]'` | YES | `'[]'` |  | No | — | `history_log` field stored on `coding_spaced_repetition`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_csr_user_due` (user_id, next_review_at, status; c); `sqlite_autoindex_coding_spaced_repetition_1` (user_id, problem_id; UNIQUE u)

## coding_submissions

Submitted code solutions, language, test pass counts, and evaluation feedback.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `coding_submissions`. |
| `student_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | — | YES | — |  | No | — | `analysis_id` field stored on `coding_submissions`. |
| `question_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_title` field stored on `coding_submissions`. |
| `company_name` | `TEXT` | `NOT NULL, DEFAULT 'General'` | NO | `'General'` |  | No | — | `company_name` field stored on `coding_submissions`. |
| `language` | `TEXT` | `NOT NULL, DEFAULT 'python'` | NO | `'python'` |  | No | — | `language` field stored on `coding_submissions`. |
| `code` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `passed` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `passed` field stored on `coding_submissions`. |
| `score` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `score` field stored on `coding_submissions`. |
| `tests_passed` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `tests_passed` field stored on `coding_submissions`. |
| `total_tests` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_tests` field stored on `coding_submissions`. |
| `test_results_json` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `complexity_analysis` | `TEXT` | — | YES | — |  | No | — | `complexity_analysis` field stored on `coding_submissions`. |
| `feedback` | `TEXT` | — | YES | — |  | No | — | `feedback` field stored on `coding_submissions`. |
| `submitted_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `coding_submissions`. |

- **Foreign Keys:** None
- **Indexes:** `idx_coding_subs_analysis` (analysis_id; c); `idx_coding_subs_student` (student_id, submitted_at; c); `sqlite_autoindex_coding_submissions_1` (id; UNIQUE pk)

## cohort_benchmarks

Aggregated non-identifying cohort skill and readiness benchmarks.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `cohort_benchmarks`. |
| `analysis_id` | `TEXT` | — | YES | — |  | No | — | `analysis_id` field stored on `cohort_benchmarks`. |
| `student_handle` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `student_handle` field stored on `cohort_benchmarks`. |
| `department` | `TEXT` | `NOT NULL, DEFAULT 'Computer Science'` | NO | `'Computer Science'` |  | **Yes** (Academic & Career Profile) | [Shared Non-Personal Reference Data](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `grad_year` | `INTEGER` | `NOT NULL, DEFAULT 2026` | NO | `2026` |  | **Yes** (Academic & Career Profile) | [Shared Non-Personal Reference Data](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `ats_score` | `INTEGER` | `NOT NULL, DEFAULT 70` | NO | `70` |  | No | — | `ats_score` field stored on `cohort_benchmarks`. |
| `job_match_score` | `INTEGER` | `NOT NULL, DEFAULT 65` | NO | `65` |  | No | — | `job_match_score` field stored on `cohort_benchmarks`. |
| `overall_score` | `REAL` | `NOT NULL, DEFAULT 67.5` | NO | `67.5` |  | No | — | `overall_score` field stored on `cohort_benchmarks`. |
| `target_company` | `TEXT` | `NOT NULL, DEFAULT 'General'` | NO | `'General'` |  | **Yes** (Academic & Career Profile) | [Shared Non-Personal Reference Data](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `skills_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `skills_count` field stored on `cohort_benchmarks`. |
| `tier` | `TEXT` | `NOT NULL, DEFAULT 'Silver'` | NO | `'Silver'` |  | No | — | `tier` field stored on `cohort_benchmarks`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_cohort_analysis_id` (analysis_id; c); `idx_cohort_dept_score` (department, overall_score; c); `idx_cohort_dept_year` (department, grad_year; c); `idx_cohort_overall` (overall_score; c); `sqlite_autoindex_cohort_benchmarks_1` (id; UNIQUE pk)

## company_change_events

Stores `company_change_events` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `company_change_events`. |
| `company_id` | `TEXT` | `NOT NULL, UNIQUE (company_id, change_fingerprint)` | NO | — |  | No | — | `company_id` field stored on `company_change_events`. |
| `change_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `change_type` field stored on `company_change_events`. |
| `change_fingerprint` | `TEXT` | `NOT NULL, UNIQUE (company_id, change_fingerprint)` | NO | — |  | No | — | `change_fingerprint` field stored on `company_change_events`. |
| `change_summary` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `change_summary` field stored on `company_change_events`. |
| `details_json` | `TEXT` | `DEFAULT '{}'` | YES | `'{}'` |  | No | — | `details_json` field stored on `company_change_events`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_change_events_company` (company_id, created_at; c); `sqlite_autoindex_company_change_events_1` (company_id, change_fingerprint; UNIQUE u)

## company_eligibility_rules

Stores `company_eligibility_rules` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `company_eligibility_rules`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `company_eligibility_rules`. |
| `role_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_title` field stored on `company_eligibility_rules`. |
| `ctc_lpa` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `ctc_lpa` field stored on `company_eligibility_rules`. |
| `min_cgpa` | `REAL` | `NOT NULL` | NO | — |  | No | — | `min_cgpa` field stored on `company_eligibility_rules`. |
| `min_tenth_pct` | `REAL` | `NOT NULL` | NO | — |  | No | — | `min_tenth_pct` field stored on `company_eligibility_rules`. |
| `min_twelfth_pct` | `REAL` | `NOT NULL` | NO | — |  | No | — | `min_twelfth_pct` field stored on `company_eligibility_rules`. |
| `max_active_backlogs` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `allowed_branches_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `allowed_branches_json` field stored on `company_eligibility_rules`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_company_elig_user` (user_id; c); `idx_eligibility_rules_user` (user_id, created_at; c); `sqlite_autoindex_company_eligibility_rules_1` (id; UNIQUE pk)

## company_import_audit_logs

Stores `company_import_audit_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `company_import_audit_logs`. |
| `admin_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `admin_id` field stored on `company_import_audit_logs`. |
| `action` | `TEXT` | `NOT NULL, DEFAULT 'bulk_import'` | NO | `'bulk_import'` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `filename` | `TEXT` | — | YES | — |  | No | — | `filename` field stored on `company_import_audit_logs`. |
| `duplicate_strategy` | `TEXT` | `NOT NULL, DEFAULT 'skip'` | NO | `'skip'` |  | No | — | `duplicate_strategy` field stored on `company_import_audit_logs`. |
| `total_rows` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_rows` field stored on `company_import_audit_logs`. |
| `created_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `created_count` field stored on `company_import_audit_logs`. |
| `updated_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `updated_count` field stored on `company_import_audit_logs`. |
| `skipped_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `skipped_count` field stored on `company_import_audit_logs`. |
| `invalid_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `invalid_count` field stored on `company_import_audit_logs`. |
| `details_json` | `TEXT` | — | YES | — |  | No | — | `details_json` field stored on `company_import_audit_logs`. |
| `ip_address` | `TEXT` | — | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_company_import_audit_created` (created_at; c); `sqlite_autoindex_company_import_audit_logs_1` (id; UNIQUE pk)

## company_ppt_notes

Stores `company_ppt_notes` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `company_ppt_notes`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `company_ppt_notes`. |
| `target_role` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `session_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `session_date` field stored on `company_ppt_notes`. |
| `team_product_focus` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `team_product_focus` field stored on `company_ppt_notes`. |
| `compensation_bond_details` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `compensation_bond_details` field stored on `company_ppt_notes`. |
| `tech_stack_mentioned` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `tech_stack_mentioned` field stored on `company_ppt_notes`. |
| `smart_questions` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `smart_questions` field stored on `company_ppt_notes`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_company_ppt_notes_user` (user_id; c); `sqlite_autoindex_company_ppt_notes_1` (id; UNIQUE pk)

## company_preparation_checklists

Stores `company_preparation_checklists` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `company_preparation_checklists`. |
| `student_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `company_preparation_checklists`. |
| `checklist_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `checklist_json` field stored on `company_preparation_checklists`. |
| `completion_percentage` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `completion_percentage` field stored on `company_preparation_checklists`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_checklist_student_comp` (student_id, company_name; UNIQUE c); `sqlite_autoindex_company_preparation_checklists_1` (id; UNIQUE pk)
- **Table Checks:** `checklist_json TEXT NOT NULL`

## company_profile_suggestions

Stores `company_profile_suggestions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `company_profile_suggestions`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `company_profile_suggestions`. |
| `suggestion_type` | `TEXT` | `NOT NULL, DEFAULT 'new'` | NO | `'new'` |  | No | — | `suggestion_type` field stored on `company_profile_suggestions`. |
| `target_company_id` | `TEXT` | — | YES | — |  | No | — | `target_company_id` field stored on `company_profile_suggestions`. |
| `existing_company_name` | `TEXT` | — | YES | — |  | No | — | `existing_company_name` field stored on `company_profile_suggestions`. |
| `industry` | `TEXT` | — | YES | — |  | No | — | `industry` field stored on `company_profile_suggestions`. |
| `website_url` | `TEXT` | — | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| `careers_url` | `TEXT` | — | YES | — |  | No | — | `careers_url` field stored on `company_profile_suggestions`. |
| `hiring_tier` | `TEXT` | — | YES | — |  | No | — | `hiring_tier` field stored on `company_profile_suggestions`. |
| `hiring_workflow_json` | `TEXT` | `DEFAULT '[]'` | YES | `'[]'` |  | No | — | `hiring_workflow_json` field stored on `company_profile_suggestions`. |
| `primary_tech_stack_json` | `TEXT` | `DEFAULT '[]'` | YES | `'[]'` |  | No | — | `primary_tech_stack_json` field stored on `company_profile_suggestions`. |
| `typical_ctc_range` | `TEXT` | — | YES | — |  | No | — | `typical_ctc_range` field stored on `company_profile_suggestions`. |
| `headquarters` | `TEXT` | — | YES | — |  | No | — | `headquarters` field stored on `company_profile_suggestions`. |
| `overview` | `TEXT` | — | YES | — |  | No | — | `overview` field stored on `company_profile_suggestions`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `submitter_name` | `TEXT` | `DEFAULT 'Anonymous Student'` | YES | `'Anonymous Student'` |  | No | — | `submitter_name` field stored on `company_profile_suggestions`. |
| `submitter_email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `submitter_id` | `TEXT` | `DEFAULT 'default_student'` | YES | `'default_student'` |  | No | — | `submitter_id` field stored on `company_profile_suggestions`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'pending'` | NO | `'pending'` |  | No | — | `status` field stored on `company_profile_suggestions`. |
| `moderator_notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `moderated_by` | `TEXT` | — | YES | — |  | No | — | `moderated_by` field stored on `company_profile_suggestions`. |
| `moderated_at` | `TIMESTAMP` | — | YES | — |  | No | — | `moderated_at` field stored on `company_profile_suggestions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_comp_sugg_name` (company_name; c); `idx_comp_sugg_status` (status, created_at; c); `idx_comp_sugg_submitter` (submitter_id, created_at; c); `sqlite_autoindex_company_profile_suggestions_1` (id; UNIQUE pk)

## company_profiles

Stores `company_profiles` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `company_profiles`. |
| `company_name` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | No | — | `company_name` field stored on `company_profiles`. |
| `industry` | `TEXT` | `NOT NULL, DEFAULT 'Technology'` | NO | `'Technology'` |  | No | — | `industry` field stored on `company_profiles`. |
| `website_url` | `TEXT` | — | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| `careers_url` | `TEXT` | — | YES | — |  | No | — | `careers_url` field stored on `company_profiles`. |
| `logo_url` | `TEXT` | — | YES | — |  | No | — | `logo_url` field stored on `company_profiles`. |
| `overview` | `TEXT` | — | YES | — |  | No | — | `overview` field stored on `company_profiles`. |
| `hiring_tier` | `TEXT` | `NOT NULL, DEFAULT 'Tier 1'` | NO | `'Tier 1'` |  | No | — | `hiring_tier` field stored on `company_profiles`. |
| `hiring_workflow_json` | `TEXT` | `DEFAULT '[]'` | YES | `'[]'` |  | No | — | `hiring_workflow_json` field stored on `company_profiles`. |
| `primary_tech_stack_json` | `TEXT` | `DEFAULT '[]'` | YES | `'[]'` |  | No | — | `primary_tech_stack_json` field stored on `company_profiles`. |
| `typical_ctc_range` | `TEXT` | — | YES | — |  | No | — | `typical_ctc_range` field stored on `company_profiles`. |
| `headquarters` | `TEXT` | — | YES | — |  | No | — | `headquarters` field stored on `company_profiles`. |
| `is_active` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `is_active` field stored on `company_profiles`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `source` | `TEXT` | — | YES | — |  | No | — | `source` field stored on `company_profiles`. |
| `source_name` | `TEXT` | — | YES | — |  | No | — | `source_name` field stored on `company_profiles`. |
| `source_url` | `TEXT` | — | YES | — |  | No | — | `source_url` field stored on `company_profiles`. |
| `verification_status` | `TEXT` | `DEFAULT 'verified'` | YES | `'verified'` |  | No | — | `verification_status` field stored on `company_profiles`. |
| `last_updated` | `TEXT` | — | YES | — |  | No | — | `last_updated` field stored on `company_profiles`. |
| `drive_date` | `TEXT` | — | YES | — |  | No | — | `drive_date` field stored on `company_profiles`. |
| `eligibility` | `TEXT` | — | YES | — |  | No | — | `eligibility` field stored on `company_profiles`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |

- **Foreign Keys:** None
- **Indexes:** `idx_comp_prof_active` (is_active; c); `idx_comp_prof_name` (company_name; c); `idx_comp_prof_tier` (hiring_tier; c); `sqlite_autoindex_company_profiles_2` (company_name; UNIQUE u); `sqlite_autoindex_company_profiles_1` (id; UNIQUE pk)

## cs_flashcard_progress

Stores `cs_flashcard_progress` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `card_id` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | No | — | Primary key for `cs_flashcard_progress`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'new'` | NO | `'new'` |  | No | — | `status` field stored on `cs_flashcard_progress`. |
| `streak` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `streak` field stored on `cs_flashcard_progress`. |
| `review_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `review_count` field stored on `cs_flashcard_progress`. |
| `interval_days` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `interval_days` field stored on `cs_flashcard_progress`. |
| `next_review_at` | `TEXT` | — | YES | — |  | No | — | `next_review_at` field stored on `cs_flashcard_progress`. |
| `last_reviewed_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `last_reviewed_at` field stored on `cs_flashcard_progress`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_cs_flashcard_progress_1` (user_id, card_id; UNIQUE pk)

## csp_violation_summaries

De-duplicated `(directive, blocked_host, hit_count)` Content-Security-Policy violation counters (zero PII).

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `csp_violation_summaries`. |
| `directive` | `TEXT` | `NOT NULL, UNIQUE (directive, blocked_host)` | NO | — |  | No | — | `directive` field stored on `csp_violation_summaries`. |
| `blocked_host` | `TEXT` | `NOT NULL, UNIQUE (directive, blocked_host)` | NO | — |  | No | — | `blocked_host` field stored on `csp_violation_summaries`. |
| `hit_count` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `hit_count` field stored on `csp_violation_summaries`. |
| `first_seen_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `first_seen_at` field stored on `csp_violation_summaries`. |
| `last_seen_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `last_seen_at` field stored on `csp_violation_summaries`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_csp_violation_summaries_2` (directive, blocked_host; UNIQUE u); `sqlite_autoindex_csp_violation_summaries_1` (id; UNIQUE pk)

## custom_question_packs

Stores `custom_question_packs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `custom_question_packs`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `custom_question_packs`. |
| `description` | `TEXT` | — | YES | — |  | No | — | `description` field stored on `custom_question_packs`. |
| `category` | `TEXT` | `DEFAULT 'general'` | YES | `'general'` |  | No | — | `category` field stored on `custom_question_packs`. |
| `difficulty` | `TEXT` | `DEFAULT 'intermediate'` | YES | `'intermediate'` |  | No | — | `difficulty` field stored on `custom_question_packs`. |
| `questions_json` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_custom_question_packs_1` (id; UNIQUE pk)

## custom_topic_practice_sessions

Stores `custom_topic_practice_sessions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `custom_topic_practice_sessions`. |
| `student_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic_key` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic_key` field stored on `custom_topic_practice_sessions`. |
| `topic_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic_title` field stored on `custom_topic_practice_sessions`. |
| `difficulty` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `difficulty` field stored on `custom_topic_practice_sessions`. |
| `question_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_id` field stored on `custom_topic_practice_sessions`. |
| `question_text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_text` field stored on `custom_topic_practice_sessions`. |
| `candidate_answer` | `TEXT` | — | YES | — |  | No | — | `candidate_answer` field stored on `custom_topic_practice_sessions`. |
| `evaluation_json` | `TEXT` | — | YES | — |  | No | — | `evaluation_json` field stored on `custom_topic_practice_sessions`. |
| `score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `score` field stored on `custom_topic_practice_sessions`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'in_progress'` | NO | `'in_progress'` |  | No | — | `status` field stored on `custom_topic_practice_sessions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `completed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `completed_at` field stored on `custom_topic_practice_sessions`. |

- **Foreign Keys:** None
- **Indexes:** `idx_practice_student` (student_id, topic_key; c); `sqlite_autoindex_custom_topic_practice_sessions_1` (id; UNIQUE pk)

## daily_placement_prep_tasks

Stores `daily_placement_prep_tasks` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `daily_placement_prep_tasks`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, task_date, title)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `task_date` | `TEXT` | `NOT NULL, UNIQUE (user_id, task_date, title)` | NO | — |  | No | — | `task_date` field stored on `daily_placement_prep_tasks`. |
| `task_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `task_type` field stored on `daily_placement_prep_tasks`. |
| `title` | `TEXT` | `NOT NULL, UNIQUE (user_id, task_date, title)` | NO | — |  | No | — | `title` field stored on `daily_placement_prep_tasks`. |
| `target_count` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `target_count` field stored on `daily_placement_prep_tasks`. |
| `completed_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `completed_count` field stored on `daily_placement_prep_tasks`. |
| `is_completed` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_completed` field stored on `daily_placement_prep_tasks`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_dppt_user_date` (user_id, task_date; c); `sqlite_autoindex_daily_placement_prep_tasks_1` (user_id, task_date, title; UNIQUE u)

## daily_prep_checkins

Stores `daily_prep_checkins` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `daily_prep_checkins`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `checkin_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `checkin_date` field stored on `daily_prep_checkins`. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `daily_prep_checkins`. |
| `minutes_spent` | `INTEGER` | `NOT NULL, DEFAULT 30` | NO | `30` |  | No | — | `minutes_spent` field stored on `daily_prep_checkins`. |
| `note` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `note` field stored on `daily_prep_checkins`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_daily_checkins_user_date` (user_id, checkin_date; c); `sqlite_autoindex_daily_prep_checkins_1` (id; UNIQUE pk)
- **Table Checks:** `checkin_date TEXT NOT NULL`

## daily_question_submissions

Stores `daily_question_submissions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `daily_question_submissions`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, question_date)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_date` | `TEXT` | `NOT NULL, UNIQUE (student_id, question_date)` | NO | — |  | No | — | `question_date` field stored on `daily_question_submissions`. |
| `question_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_id` field stored on `daily_question_submissions`. |
| `question_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_type` field stored on `daily_question_submissions`. |
| `student_answer` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `student_answer` field stored on `daily_question_submissions`. |
| `is_correct` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_correct` field stored on `daily_question_submissions`. |
| `feedback` | `TEXT` | — | YES | — |  | No | — | `feedback` field stored on `daily_question_submissions`. |
| `submitted_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `daily_question_submissions`. |

- **Foreign Keys:** None
- **Indexes:** `idx_qotd_date` (question_date; c); `idx_qotd_student_date` (student_id, question_date; c); `sqlite_autoindex_daily_question_submissions_1` (student_id, question_date; UNIQUE u)

## daily_user_ai_usage

Stores `daily_user_ai_usage` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `daily_user_ai_usage`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, operation, usage_date)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `operation` | `TEXT` | `NOT NULL, UNIQUE (user_id, operation, usage_date)` | NO | — |  | No | — | `operation` field stored on `daily_user_ai_usage`. |
| `usage_date` | `TEXT` | `NOT NULL, UNIQUE (user_id, operation, usage_date)` | NO | — |  | No | — | `usage_date` field stored on `daily_user_ai_usage`. |
| `used_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `used_count` field stored on `daily_user_ai_usage`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_daily_quota_user_date` (user_id, usage_date; c); `sqlite_autoindex_daily_user_ai_usage_2` (user_id, operation, usage_date; UNIQUE u); `sqlite_autoindex_daily_user_ai_usage_1` (id; UNIQUE pk)

## demo_accounts

Stores `demo_accounts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `demo_accounts`. |
| `full_name` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `email` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `university` | `TEXT` | — | YES | — |  | No | — | `university` field stored on `demo_accounts`. |
| `degree` | `TEXT` | — | YES | — |  | No | — | `degree` field stored on `demo_accounts`. |
| `graduation_year` | `INTEGER` | — | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `is_demo` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `is_demo` field stored on `demo_accounts`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_demo_accounts_1` (id; UNIQUE pk)

## deprecated_api_metrics

Stores `deprecated_api_metrics` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `deprecated_api_metrics`. |
| `item_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `item_type` field stored on `deprecated_api_metrics`. |
| `item_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `item_name` field stored on `deprecated_api_metrics`. |
| `replacement` | `TEXT` | — | YES | — |  | No | — | `replacement` field stored on `deprecated_api_metrics`. |
| `endpoint` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `endpoint` field stored on `deprecated_api_metrics`. |
| `http_method` | `TEXT` | `NOT NULL, DEFAULT 'GET'` | NO | `'GET'` |  | No | — | `http_method` field stored on `deprecated_api_metrics`. |
| `user_id` | `TEXT` | `DEFAULT 'anonymous'` | YES | `'anonymous'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `client_ip` | `TEXT` | — | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `user_agent` | `TEXT` | — | YES | — |  | **Yes** (Device Metadata) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Client browser or device metadata. |
| `timestamp` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_deprecated_metrics_endpoint` (endpoint; c); `idx_deprecated_metrics_item` (item_type, item_name; c); `idx_deprecated_metrics_ts` (timestamp; c); `sqlite_autoindex_deprecated_api_metrics_1` (id; UNIQUE pk)

## drive_day_checklists

Stores `drive_day_checklists` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `drive_day_checklists`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, application_id), DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `application_id` | `TEXT` | `UNIQUE (student_id, application_id), DEFAULT ''` | YES | `''` |  | No | — | `application_id` field stored on `drive_day_checklists`. |
| `drive_mode` | `TEXT` | `NOT NULL, DEFAULT 'offline'` | NO | `'offline'` |  | No | — | `drive_mode` field stored on `drive_day_checklists`. |
| `checklist_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `checklist_json` field stored on `drive_day_checklists`. |
| `total_items` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_items` field stored on `drive_day_checklists`. |
| `completed_items` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `completed_items` field stored on `drive_day_checklists`. |
| `completion_percentage` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `completion_percentage` field stored on `drive_day_checklists`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_drive_day_checklists_app` (application_id; c); `idx_drive_day_checklists_student` (student_id; c); `sqlite_autoindex_drive_day_checklists_2` (student_id, application_id; UNIQUE u); `sqlite_autoindex_drive_day_checklists_1` (id; UNIQUE pk)
- **Table Checks:** `checklist_json TEXT NOT NULL`

## drive_logistics_plans

Stores `drive_logistics_plans` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `drive_logistics_plans`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `drive_logistics_plans`. |
| `venue_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `venue_name` field stored on `drive_logistics_plans`. |
| `venue_address` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `venue_address` field stored on `drive_logistics_plans`. |
| `drive_mode` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `drive_mode` field stored on `drive_logistics_plans`. |
| `dress_code` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `dress_code` field stored on `drive_logistics_plans`. |
| `drive_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `drive_date` field stored on `drive_logistics_plans`. |
| `reporting_time` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `reporting_time` field stored on `drive_logistics_plans`. |
| `commute_minutes` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `commute_minutes` field stored on `drive_logistics_plans`. |
| `buffer_minutes` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `buffer_minutes` field stored on `drive_logistics_plans`. |
| `morning_prep_minutes` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `morning_prep_minutes` field stored on `drive_logistics_plans`. |
| `transport_mode` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `transport_mode` field stored on `drive_logistics_plans`. |
| `checklist_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `checklist_json` field stored on `drive_logistics_plans`. |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `archived_at` | `TEXT` | — | YES | — |  | No | — | `archived_at` field stored on `drive_logistics_plans`. |
| `archived_season` | `TEXT` | — | YES | — |  | No | — | `archived_season` field stored on `drive_logistics_plans`. |
| `rollover_id` | `TEXT` | — | YES | — |  | No | — | `rollover_id` field stored on `drive_logistics_plans`. |

- **Foreign Keys:** None
- **Indexes:** `idx_drive_logistics_user` (user_id; c); `sqlite_autoindex_drive_logistics_plans_1` (id; UNIQUE pk)
- **Table Checks:** `checklist_json TEXT NOT NULL`

## drives

Stores `drives` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `drives`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `drives`. |
| `role_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_title` field stored on `drives`. |
| `min_cgpa` | `REAL` | `NOT NULL` | NO | — |  | No | — | `min_cgpa` field stored on `drives`. |
| `ctc_lpa` | `REAL` | `NOT NULL` | NO | — |  | No | — | `ctc_lpa` field stored on `drives`. |

- **Foreign Keys:** None
- **Indexes:** None

## dsa_topic_progress

Stores `dsa_topic_progress` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic_id` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | No | — | Primary key for `dsa_topic_progress`. |
| `easy_solved` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `easy_solved` field stored on `dsa_topic_progress`. |
| `medium_solved` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `medium_solved` field stored on `dsa_topic_progress`. |
| `hard_solved` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `hard_solved` field stored on `dsa_topic_progress`. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_dsa_topic_progress_1` (user_id, topic_id; UNIQUE pk)

## email_notification_preferences

Per-student email address, opt-in flags, and preferred output locale for notifications.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `output_language` | `TEXT` | `NOT NULL, DEFAULT 'en'` | NO | `'en'` |  | No | — | `output_language` field stored on `email_notification_preferences`. |
| `email_enabled` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `email_enabled` field stored on `email_notification_preferences`. |
| `notify_welcome` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `notify_welcome` field stored on `email_notification_preferences`. |
| `notify_application_created` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `notify_application_created` field stored on `email_notification_preferences`. |
| `notify_status_change` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `notify_status_change` field stored on `email_notification_preferences`. |
| `notify_interview_reminder` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `notify_interview_reminder` field stored on `email_notification_preferences`. |
| `notify_deadline_reminder` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `notify_deadline_reminder` field stored on `email_notification_preferences`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_email_notification_preferences_1` (student_id; UNIQUE pk)

## email_verification_tokens

Single-use email verification tokens issued during registration.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `email_verification_tokens`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `token_hash` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `expires_at` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `email_verification_tokens`. |
| `used_at` | `INTEGER` | `DEFAULT NULL` | YES | `NULL` |  | No | — | `used_at` field stored on `email_verification_tokens`. |
| `created_at` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_email_verif_tokens` (token_hash; c); `sqlite_autoindex_email_verification_tokens_2` (token_hash; UNIQUE u); `sqlite_autoindex_email_verification_tokens_1` (id; UNIQUE pk)

## email_writing_attempts

Student-written workplace and recruiter email practice drafts, five-dimension feedback, and suggested improvements.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `email_writing_attempts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating saved email writing attempts. |
| `scenario_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `scenario_id` field stored on `email_writing_attempts`. |
| `scenario_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `scenario_title` field stored on `email_writing_attempts`. |
| `attempt_number` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `attempt_number` field stored on `email_writing_attempts`. |
| `student_subject` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `student_subject` field stored on `email_writing_attempts`. |
| `student_body` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `student_body` field stored on `email_writing_attempts`. |
| `overall_score` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `overall_score` field stored on `email_writing_attempts`. |
| `scores_json` | `TEXT` | `NOT NULL, DEFAULT '{}'` | NO | `'{}'` |  | No | — | `scores_json` field stored on `email_writing_attempts`. |
| `feedback_json` | `TEXT` | `NOT NULL, DEFAULT '{}'` | NO | `'{}'` |  | No | — | `feedback_json` field stored on `email_writing_attempts`. |
| `suggested_subject` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `suggested_subject` field stored on `email_writing_attempts`. |
| `suggested_body` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `suggested_body` field stored on `email_writing_attempts`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_ew_attempts_student_scenario` (student_id, scenario_id, created_at; c); `sqlite_autoindex_email_writing_attempts_1` (id; UNIQUE pk)

## experience_moderation_logs

Stores `experience_moderation_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `experience_moderation_logs`. |
| `experience_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `experience_id` field stored on `experience_moderation_logs`. |
| `action` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `previous_status` | `TEXT` | — | YES | — |  | No | — | `previous_status` field stored on `experience_moderation_logs`. |
| `new_status` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `new_status` field stored on `experience_moderation_logs`. |
| `moderator_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `moderator_id` field stored on `experience_moderation_logs`. |
| `reason` | `TEXT` | — | YES | — |  | No | — | `reason` field stored on `experience_moderation_logs`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_mod_logs_exp` (experience_id; c); `sqlite_autoindex_experience_moderation_logs_1` (id; UNIQUE pk)

## explanation_feedback

Stores `explanation_feedback` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `explanation_id` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | No | — | Primary key for `explanation_feedback`. |
| `feedback_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `feedback_type` field stored on `explanation_feedback`. |
| `comment` | `TEXT` | — | YES | — |  | No | — | `comment` field stored on `explanation_feedback`. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_explanation_feedback_1` (user_id, explanation_id; UNIQUE pk)

## extempore_attempts

One-minute extempore speaking practice transcripts, pace/filler metrics, and structure feedback.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `extempore_attempts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating extempore speaking attempts. |
| `topic_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic_id` field stored on `extempore_attempts`. |
| `topic_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic_title` field stored on `extempore_attempts`. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `extempore_attempts`. |
| `input_mode` | `TEXT` | `NOT NULL, DEFAULT 'typed'` | NO | `'typed'` |  | No | — | `input_mode` field stored on `extempore_attempts`. |
| `duration_seconds` | `INTEGER` | `NOT NULL, DEFAULT 60` | NO | `60` |  | No | — | `duration_seconds` field stored on `extempore_attempts`. |
| `word_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `word_count` field stored on `extempore_attempts`. |
| `words_per_minute` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `words_per_minute` field stored on `extempore_attempts`. |
| `filler_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `filler_count` field stored on `extempore_attempts`. |
| `structure_score` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `structure_score` field stored on `extempore_attempts`. |
| `overall_score` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `overall_score` field stored on `extempore_attempts`. |
| `transcript` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `feedback_json` | `TEXT` | `NOT NULL, DEFAULT '{}'` | NO | `'{}'` |  | No | — | `feedback_json` field stored on `extempore_attempts`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_extempore_student_created` (student_id, created_at; c); `sqlite_autoindex_extempore_attempts_1` (id; UNIQUE pk)

## faculty_interventions

Stores `faculty_interventions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `faculty_interventions`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `student_name` | `TEXT` | — | YES | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `student_email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `department` | `TEXT` | `NOT NULL, DEFAULT 'Computer Science'` | NO | `'Computer Science'` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `graduation_year` | `INTEGER` | `NOT NULL, DEFAULT 2026` | NO | `2026` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `faculty_interventions`. |
| `urgency_level` | `TEXT` | `NOT NULL, DEFAULT 'medium'` | NO | `'medium'` |  | No | — | `urgency_level` field stored on `faculty_interventions`. |
| `explanation` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `explanation` field stored on `faculty_interventions`. |
| `explanation_detail` | `TEXT` | — | YES | — |  | No | — | `explanation_detail` field stored on `faculty_interventions`. |
| `suggested_action` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'pending'` | NO | `'pending'` |  | No | — | `status` field stored on `faculty_interventions`. |
| `snoozed_until` | `TEXT` | — | YES | — |  | No | — | `snoozed_until` field stored on `faculty_interventions`. |
| `action_notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `resolved_by` | `TEXT` | — | YES | — |  | No | — | `resolved_by` field stored on `faculty_interventions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_fac_int_category` (category; c); `idx_fac_int_status` (status, urgency_level; c); `idx_fac_int_student` (student_id, category; c); `sqlite_autoindex_faculty_interventions_1` (id; UNIQUE pk)

## failed_login_attempts

Stores `failed_login_attempts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `failed_login_attempts`. |
| `identifier` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `identifier` field stored on `failed_login_attempts`. |
| `ip_address` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `attempted_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | `attempted_at` field stored on `failed_login_attempts`. |

- **Foreign Keys:** None
- **Indexes:** `idx_failed_login_ident_time` (identifier, attempted_at; c); `idx_failed_login_ip_time` (ip_address, attempted_at; c)

## feature_flag_audit_logs

Stores `feature_flag_audit_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `feature_flag_audit_logs`. |
| `flag_key` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `flag_key` field stored on `feature_flag_audit_logs`. |
| `admin_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `admin_id` field stored on `feature_flag_audit_logs`. |
| `action` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `previous_state` | `TEXT` | — | YES | — |  | No | — | `previous_state` field stored on `feature_flag_audit_logs`. |
| `new_state` | `TEXT` | — | YES | — |  | No | — | `new_state` field stored on `feature_flag_audit_logs`. |
| `details` | `TEXT` | — | YES | — |  | No | — | `details` field stored on `feature_flag_audit_logs`. |
| `ip_address` | `TEXT` | — | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_ff_audit_created` (created_at; c); `idx_ff_audit_flag` (flag_key; c); `sqlite_autoindex_feature_flag_audit_logs_1` (id; UNIQUE pk)

## feature_flags

Administrative feature toggle and percentage rollout configuration.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `key` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `feature_flags`. |
| `description` | `TEXT` | — | YES | — |  | No | — | `description` field stored on `feature_flags`. |
| `is_enabled` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_enabled` field stored on `feature_flags`. |
| `rollout_percentage` | `INTEGER` | `NOT NULL, DEFAULT 100` | NO | `100` |  | No | — | `rollout_percentage` field stored on `feature_flags`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_feature_flags_1` (key; UNIQUE pk)

## feature_usage_daily

Stores `feature_usage_daily` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `usage_date` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | No | — | Primary key for `feature_usage_daily`. |
| `feature_key` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | No | — | Primary key for `feature_usage_daily`. |
| `count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `count` field stored on `feature_usage_daily`. |

- **Foreign Keys:** None
- **Indexes:** `idx_feature_usage_daily_date` (usage_date; c); `sqlite_autoindex_feature_usage_daily_1` (usage_date, feature_key; UNIQUE pk)

## feature_usage_settings

Stores `feature_usage_settings` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `setting_key` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `feature_usage_settings`. |
| `setting_value` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `setting_value` field stored on `feature_usage_settings`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_feature_usage_settings_1` (setting_key; UNIQUE pk)

## gd_practice_attempts

Group discussion practice essays and AI evaluation feedback scores.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `gd_practice_attempts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic_id` | `TEXT` | — | YES | — |  | No | — | `topic_id` field stored on `gd_practice_attempts`. |
| `topic_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic_title` field stored on `gd_practice_attempts`. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `gd_practice_attempts`. |
| `contribution_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `contribution_type` field stored on `gd_practice_attempts`. |
| `contribution_text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `contribution_text` field stored on `gd_practice_attempts`. |
| `word_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `word_count` field stored on `gd_practice_attempts`. |
| `overall_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `overall_score` field stored on `gd_practice_attempts`. |
| `content_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `content_score` field stored on `gd_practice_attempts`. |
| `structure_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `structure_score` field stored on `gd_practice_attempts`. |
| `balance_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `balance_score` field stored on `gd_practice_attempts`. |
| `clarity_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `clarity_score` field stored on `gd_practice_attempts`. |
| `stronger_opening` | `TEXT` | — | YES | — |  | No | — | `stronger_opening` field stored on `gd_practice_attempts`. |
| `missed_counterpoint` | `TEXT` | — | YES | — |  | No | — | `missed_counterpoint` field stored on `gd_practice_attempts`. |
| `feedback_json` | `TEXT` | — | YES | — |  | No | — | `feedback_json` field stored on `gd_practice_attempts`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_gd_attempts_student` (student_id, created_at; c); `sqlite_autoindex_gd_practice_attempts_1` (id; UNIQUE pk)

## gd_practice_sessions

Stores `gd_practice_sessions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `gd_practice_sessions`. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `gd_practice_sessions`. |
| `topic` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic` field stored on `gd_practice_sessions`. |
| `overall_score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `overall_score` field stored on `gd_practice_sessions`. |
| `result_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `result_json` field stored on `gd_practice_sessions`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_gd_practice_sessions_1` (id; UNIQUE pk)

## gemini_api_logs

Aggregated Gemini API token and estimated cost logs without candidate prompt content.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `gemini_api_logs`. |
| `endpoint` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `endpoint` field stored on `gemini_api_logs`. |
| `model_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `model_name` field stored on `gemini_api_logs`. |
| `prompt_tokens` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `prompt_tokens` field stored on `gemini_api_logs`. |
| `candidate_tokens` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `candidate_tokens` field stored on `gemini_api_logs`. |
| `total_tokens` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `total_tokens` field stored on `gemini_api_logs`. |
| `estimated_cost_usd` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | No | — | `estimated_cost_usd` field stored on `gemini_api_logs`. |
| `latency_ms` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `latency_ms` field stored on `gemini_api_logs`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'success'` | NO | `'success'` |  | No | — | `status` field stored on `gemini_api_logs`. |
| `error_message` | `TEXT` | — | YES | — |  | No | — | `error_message` field stored on `gemini_api_logs`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_gemini_api_logs_created` (created_at; c); `idx_gemini_api_logs_status` (status; c); `sqlite_autoindex_gemini_api_logs_1` (id; UNIQUE pk)

## hackathon_achievements

Hackathon and contest entries logged by students with generated resume bullets and resume-inclusion tracking.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `hackathon_achievements`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating hackathon and contest entries. |
| `event_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `event_name` field stored on `hackathon_achievements`. |
| `event_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `event_date` field stored on `hackathon_achievements`. |
| `event_year` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `event_year` field stored on `hackathon_achievements`. |
| `role` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role` field stored on `hackathon_achievements`. |
| `project_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `project_name` field stored on `hackathon_achievements`. |
| `result` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `project_link` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `project_link` field stored on `hackathon_achievements`. |
| `added_to_resume` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `added_to_resume` field stored on `hackathon_achievements`. |
| `suggested_bullets_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `suggested_bullets_json` field stored on `hackathon_achievements`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_hackathons_student_result` (student_id, result; c); `idx_hackathons_student_year` (student_id, event_year, event_date; c); `sqlite_autoindex_hackathon_achievements_1` (id; UNIQUE pk)

## in_app_notifications

Stores `in_app_notifications` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `in_app_notifications`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `in_app_notifications`. |
| `message` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `message` field stored on `in_app_notifications`. |
| `category` | `TEXT` | `DEFAULT 'system_alert'` | YES | `'system_alert'` |  | No | — | `category` field stored on `in_app_notifications`. |
| `priority` | `TEXT` | `DEFAULT 'normal'` | YES | `'normal'` |  | No | — | `priority` field stored on `in_app_notifications`. |
| `action_url` | `TEXT` | — | YES | — |  | No | — | `action_url` field stored on `in_app_notifications`. |
| `is_read` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_read` field stored on `in_app_notifications`. |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_ian_student_read` (student_id, is_read; c)

## inactive_account_warnings

Tracks 30-day and 7-day inactivity warning notices sent prior to automated account deletion.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `inactive_account_warnings`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, threshold_days)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `threshold_days` | `INTEGER` | `NOT NULL, UNIQUE (user_id, threshold_days)` | NO | — |  | No | — | `threshold_days` field stored on `inactive_account_warnings`. |
| `sent_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | `sent_at` field stored on `inactive_account_warnings`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_inactive_warnings_user` (user_id; c); `sqlite_autoindex_inactive_account_warnings_1` (user_id, threshold_days; UNIQUE u)

## interview_answers

Stores `interview_answers` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `interview_answers`. |
| `session_id` | `TEXT` | `NOT NULL, UNIQUE (session_id, question_index), FOREIGN KEY -> interviews.id` | NO | — |  | No | — | References `interviews.id`. |
| `analysis_id` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `analysis_id` field stored on `interview_answers`. |
| `question_index` | `INTEGER` | `NOT NULL, UNIQUE (session_id, question_index)` | NO | — |  | No | — | `question_index` field stored on `interview_answers`. |
| `question_text` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `question_text` field stored on `interview_answers`. |
| `question_type` | `TEXT` | `NOT NULL, DEFAULT 'Technical'` | NO | `'Technical'` |  | No | — | `question_type` field stored on `interview_answers`. |
| `answer_text` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `score` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `score` field stored on `interview_answers`. |
| `technical_accuracy` | `REAL` | — | YES | — |  | No | — | `technical_accuracy` field stored on `interview_answers`. |
| `communication_score` | `REAL` | — | YES | — |  | No | — | `communication_score` field stored on `interview_answers`. |
| `confidence_score` | `REAL` | — | YES | — |  | No | — | `confidence_score` field stored on `interview_answers`. |
| `verbal_clarity_score` | `REAL` | — | YES | — |  | No | — | `verbal_clarity_score` field stored on `interview_answers`. |
| `evaluation_json` | `TEXT` | `NOT NULL, DEFAULT '{}'` | NO | `'{}'` |  | No | — | `evaluation_json` field stored on `interview_answers`. |
| `attempt_number` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `attempt_number` field stored on `interview_answers`. |
| `submitted_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `interview_answers`. |

- **Foreign Keys:** `session_id` -> `interviews(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `sqlite_autoindex_interview_answers_1` (session_id, question_index; UNIQUE u)

## interview_communication_feedback

Stores `interview_communication_feedback` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `interview_communication_feedback`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `session_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `session_id` field stored on `interview_communication_feedback`. |
| `question_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_id` field stored on `interview_communication_feedback`. |
| `answer_text` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `communication_score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `communication_score` field stored on `interview_communication_feedback`. |
| `length_status` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `length_status` field stored on `interview_communication_feedback`. |
| `filler_words_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `filler_words_count` field stored on `interview_communication_feedback`. |
| `filler_words_breakdown` | `TEXT` | `DEFAULT '{}'` | YES | `'{}'` |  | No | — | `filler_words_breakdown` field stored on `interview_communication_feedback`. |
| `has_vague_opener` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `has_vague_opener` field stored on `interview_communication_feedback`. |
| `has_conclusion` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `has_conclusion` field stored on `interview_communication_feedback`. |
| `repetition_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `repetition_score` field stored on `interview_communication_feedback`. |
| `suggestions` | `TEXT` | `DEFAULT '[]'` | YES | `'[]'` |  | No | — | `suggestions` field stored on `interview_communication_feedback`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_icf_user_sess` (user_id, session_id; c)

## interview_experience_helpful_votes

Stores `interview_experience_helpful_votes` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `interview_experience_helpful_votes`. |
| `experience_id` | `TEXT` | `NOT NULL, UNIQUE (experience_id, student_id)` | NO | — |  | No | — | `experience_id` field stored on `interview_experience_helpful_votes`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (experience_id, student_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_helpful_votes_exp` (experience_id; c); `idx_helpful_votes_student` (student_id; c); `sqlite_autoindex_interview_experience_helpful_votes_2` (experience_id, student_id; UNIQUE u); `sqlite_autoindex_interview_experience_helpful_votes_1` (id; UNIQUE pk)

## interview_experiences

Student-submitted campus interview experience reports and moderation state.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `interview_experiences`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `candidate_name` | `TEXT` | `NOT NULL, DEFAULT 'Anonymous Candidate'` | NO | `'Anonymous Candidate'` |  | No | — | `candidate_name` field stored on `interview_experiences`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `interview_experiences`. |
| `role_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_title` field stored on `interview_experiences`. |
| `interview_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `interview_date` field stored on `interview_experiences`. |
| `rounds_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `rounds_json` field stored on `interview_experiences`. |
| `overall_verdict` | `TEXT` | `NOT NULL, DEFAULT 'Offer'` | NO | `'Offer'` |  | No | — | `overall_verdict` field stored on `interview_experiences`. |
| `difficulty_level` | `TEXT` | `NOT NULL, DEFAULT 'Medium'` | NO | `'Medium'` |  | No | — | `difficulty_level` field stored on `interview_experiences`. |
| `tips_and_preparation` | `TEXT` | — | YES | — |  | No | — | `tips_and_preparation` field stored on `interview_experiences`. |
| `helpful_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `helpful_count` field stored on `interview_experiences`. |
| `reported_flag` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `reported_flag` field stored on `interview_experiences`. |
| `report_reason` | `TEXT` | — | YES | — |  | No | — | `report_reason` field stored on `interview_experiences`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `moderation_status` | `TEXT` | `NOT NULL, DEFAULT 'approved'` | NO | `'approved'` |  | No | — | `moderation_status` field stored on `interview_experiences`. |
| `moderated_by` | `TEXT` | — | YES | — |  | No | — | `moderated_by` field stored on `interview_experiences`. |
| `moderation_notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `moderated_at` | `TIMESTAMP` | — | YES | — |  | No | — | `moderated_at` field stored on `interview_experiences`. |

- **Foreign Keys:** None
- **Indexes:** `idx_exp_mod_flagged` (reported_flag; c); `idx_exp_mod_status` (moderation_status; c); `idx_experiences_company` (company_name, interview_date; c); `idx_experiences_helpful` (helpful_count, interview_date; c); `idx_experiences_reported_date` (reported_flag, interview_date, created_at; c); `idx_experiences_student` (student_id, created_at; c); `sqlite_autoindex_interview_experiences_1` (id; UNIQUE pk)

## interview_flashcard_reviews

Stores `interview_flashcard_reviews` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `interview_flashcard_reviews`. |
| `card_id` | `INTEGER` | `NOT NULL, FOREIGN KEY -> interview_flashcards.id` | NO | — |  | No | — | References `interview_flashcards.id`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `rating` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `rating` field stored on `interview_flashcard_reviews`. |
| `interval_days` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `interval_days` field stored on `interview_flashcard_reviews`. |
| `ease_factor` | `REAL` | `NOT NULL` | NO | — |  | No | — | `ease_factor` field stored on `interview_flashcard_reviews`. |
| `reviewed_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `reviewed_at` field stored on `interview_flashcard_reviews`. |

- **Foreign Keys:** `card_id` -> `interview_flashcards(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** None

## interview_flashcards

Stores `interview_flashcards` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `interview_flashcards`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, question_hash)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_hash` | `TEXT` | `NOT NULL, UNIQUE (student_id, question_hash)` | NO | — |  | No | — | `question_hash` field stored on `interview_flashcards`. |
| `question` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question` field stored on `interview_flashcards`. |
| `category` | `TEXT` | `DEFAULT 'Interview'` | YES | `'Interview'` |  | No | — | `category` field stored on `interview_flashcards`. |
| `topic` | `TEXT` | `DEFAULT 'General'` | YES | `'General'` |  | No | — | `topic` field stored on `interview_flashcards`. |
| `difficulty` | `TEXT` | `DEFAULT 'Medium'` | YES | `'Medium'` |  | No | — | `difficulty` field stored on `interview_flashcards`. |
| `model_answer` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `model_answer` field stored on `interview_flashcards`. |
| `key_points` | `TEXT` | `DEFAULT '[]'` | YES | `'[]'` |  | No | — | `key_points` field stored on `interview_flashcards`. |
| `source_score` | `REAL` | — | YES | — |  | No | — | `source_score` field stored on `interview_flashcards`. |
| `repetition_number` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `repetition_number` field stored on `interview_flashcards`. |
| `ease_factor` | `REAL` | `DEFAULT 2.5` | YES | `2.5` |  | No | — | `ease_factor` field stored on `interview_flashcards`. |
| `interval_days` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `interval_days` field stored on `interview_flashcards`. |
| `next_review_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `next_review_at` field stored on `interview_flashcards`. |
| `last_reviewed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_reviewed_at` field stored on `interview_flashcards`. |
| `status` | `TEXT` | `DEFAULT 'active'` | YES | `'active'` |  | No | — | `status` field stored on `interview_flashcards`. |
| `review_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `review_count` field stored on `interview_flashcards`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_interview_fc_student_due` (student_id, next_review_at, status; c); `idx_interview_fc_student_status` (student_id, status; c); `sqlite_autoindex_interview_flashcards_1` (student_id, question_hash; UNIQUE u)

## interview_preparation_notes

Stores `interview_preparation_notes` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `interview_preparation_notes`. |
| `student_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `interview_preparation_notes`. |
| `description` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `description` field stored on `interview_preparation_notes`. |
| `category` | `TEXT` | `NOT NULL, DEFAULT 'Technical'` | NO | `'Technical'` |  | No | — | `category` field stored on `interview_preparation_notes`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_prep_notes_student_cat_updated` (student_id, category, updated_at; c); `idx_prep_notes_student_category` (student_id, category; c); `idx_prep_notes_student_created` (student_id, created_at; c); `idx_prep_notes_student_updated` (student_id, updated_at, created_at; c); `sqlite_autoindex_interview_preparation_notes_1` (id; UNIQUE pk)

## interview_recovery_sessions

Stores `interview_recovery_sessions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `session_key` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `interview_recovery_sessions`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `analysis_id` field stored on `interview_recovery_sessions`. |
| `current_question_index` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `current_question_index` field stored on `interview_recovery_sessions`. |
| `current_question_text` | `TEXT` | — | YES | — |  | No | — | `current_question_text` field stored on `interview_recovery_sessions`. |
| `draft_answer` | `TEXT` | — | YES | — |  | No | — | `draft_answer` field stored on `interview_recovery_sessions`. |
| `last_saved_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `last_saved_at` field stored on `interview_recovery_sessions`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_interview_recovery_sessions_1` (session_key; UNIQUE pk)

## interview_session_state

Stores `interview_session_state` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `session_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `interview_session_state`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> analyses.id` | NO | — |  | No | — | References `analyses.id`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'In Progress'` | NO | `'In Progress'` |  | No | — | `status` field stored on `interview_session_state`. |
| `current_question_index` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `current_question_index` field stored on `interview_session_state`. |
| `total_questions` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_questions` field stored on `interview_session_state`. |
| `saved_draft_answer` | `TEXT` | — | YES | — |  | No | — | `saved_draft_answer` field stored on `interview_session_state`. |
| `last_paused_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_paused_at` field stored on `interview_session_state`. |
| `last_resumed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_resumed_at` field stored on `interview_session_state`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `analysis_id` -> `analyses(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_sess_state_analysis` (analysis_id; c); `idx_sess_state_student` (student_id, status; c); `sqlite_autoindex_interview_session_state_1` (session_id; UNIQUE pk)

## interviews

Interactive mock interview sessions, generated questions, candidate answers, scores, and completion state.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `interviews`. |
| `analysis_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> analyses.id` | NO | — |  | No | — | References `analyses.id`. |
| `current_question_index` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `current_question_index` field stored on `interviews`. |
| `questions_json` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `answers_json` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `completed` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `completed` field stored on `interviews`. |
| `status` | `TEXT` | `DEFAULT 'In Progress'` | YES | `'In Progress'` |  | No | — | `status` field stored on `interviews`. |

- **Foreign Keys:** `analysis_id` -> `analyses(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_interviews_analysis_completed` (analysis_id, completed; c); `idx_interviews_analysis_id` (analysis_id; c); `sqlite_autoindex_interviews_1` (id; UNIQUE pk)

## job_application_activity_timeline

Stores `job_application_activity_timeline` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `job_application_activity_timeline`. |
| `application_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> job_applications.id` | NO | — |  | No | — | References `job_applications.id`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `event_type` | `TEXT` | `NOT NULL, DEFAULT 'status_change'` | NO | `'status_change'` |  | No | — | `event_type` field stored on `job_application_activity_timeline`. |
| `previous_status` | `TEXT` | — | YES | — |  | No | — | `previous_status` field stored on `job_application_activity_timeline`. |
| `new_status` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `new_status` field stored on `job_application_activity_timeline`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `application_id` -> `job_applications(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_timeline_app` (application_id, created_at; c); `idx_timeline_student` (student_id; c); `sqlite_autoindex_job_application_activity_timeline_1` (id; UNIQUE pk)

## job_application_contacts

Recruiter contact details and follow-up notes associated with tracked job applications.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `job_application_contacts`. |
| `application_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> job_applications.id` | NO | — |  | No | — | References `job_applications.id`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `name` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `role` | `TEXT` | — | YES | — |  | No | — | `role` field stored on `job_application_contacts`. |
| `email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `phone` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Telephone number or direct contact information supplied by user. |
| `linkedin_url` | `TEXT` | — | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `application_id` -> `job_applications(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_job_app_contacts_app` (application_id, student_id; c); `sqlite_autoindex_job_application_contacts_1` (id; UNIQUE pk)

## job_applications

Student job application tracker entries including company, role, status stage, notes, and deadlines.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `job_applications`. |
| `student_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `job_applications`. |
| `role_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_title` field stored on `job_applications`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'Applied'` | NO | `'Applied'` |  | No | — | `status` field stored on `job_applications`. |
| `application_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `application_date` field stored on `job_applications`. |
| `job_url` | `TEXT` | — | YES | — |  | No | — | `job_url` field stored on `job_applications`. |
| `job_description` | `TEXT` | — | YES | — |  | No | — | `job_description` field stored on `job_applications`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `location` | `TEXT` | `DEFAULT 'Remote'` | YES | `'Remote'` |  | No | — | `location` field stored on `job_applications`. |
| `job_type` | `TEXT` | `DEFAULT 'Full-Time'` | YES | `'Full-Time'` |  | No | — | `job_type` field stored on `job_applications`. |
| `experience_level` | `TEXT` | `DEFAULT 'Entry-Level'` | YES | `'Entry-Level'` |  | No | — | `experience_level` field stored on `job_applications`. |
| `deadline_date` | `TEXT` | — | YES | — |  | No | — | `deadline_date` field stored on `job_applications`. |
| `resume_analysis_id` | `TEXT` | — | YES | — |  | No | — | `resume_analysis_id` field stored on `job_applications`. |
| `resume_filename` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `resume_version` | `INTEGER` | — | YES | — |  | No | — | `resume_version` field stored on `job_applications`. |
| `job_description_snapshot` | `TEXT` | — | YES | — |  | No | — | `job_description_snapshot` field stored on `job_applications`. |
| `tags` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `tags` field stored on `job_applications`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `is_archived` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_archived` field stored on `job_applications`. |
| `cycle_number` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `cycle_number` field stored on `job_applications`. |
| `scheduled_at_utc` | `TEXT` | — | YES | — |  | No | — | `scheduled_at_utc` field stored on `job_applications`. |
| `duration_minutes` | `INTEGER` | `DEFAULT 60` | YES | `60` |  | No | — | `duration_minutes` field stored on `job_applications`. |
| `archived_at` | `TEXT` | — | YES | — |  | No | — | `archived_at` field stored on `job_applications`. |
| `archived_season` | `TEXT` | — | YES | — |  | No | — | `archived_season` field stored on `job_applications`. |
| `rollover_id` | `TEXT` | — | YES | — |  | No | — | `rollover_id` field stored on `job_applications`. |
| `recruiter_email` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `follow_up_date` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `follow_up_date` field stored on `job_applications`. |
| `priority_tag` | `TEXT` | `DEFAULT 'normal'` | YES | `'normal'` |  | No | — | `priority_tag` field stored on `job_applications`. |

- **Foreign Keys:** None
- **Indexes:** `idx_job_applications_student` (student_id, created_at; c); `idx_job_apps_company` (student_id, company_name; c); `idx_job_apps_resume_analysis` (resume_analysis_id; c); `idx_job_apps_student_appdate` (student_id, application_date, created_at; c); `idx_job_apps_student_status` (student_id, status; c); `sqlite_autoindex_job_applications_1` (id; UNIQUE pk)

## mock_assessment_attempts

Stores `mock_assessment_attempts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `mock_assessment_attempts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `pattern_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `pattern_id` field stored on `mock_assessment_attempts`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `mock_assessment_attempts`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'in_progress'` | NO | `'in_progress'` |  | No | — | `status` field stored on `mock_assessment_attempts`. |
| `allow_pause` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `allow_pause` field stored on `mock_assessment_attempts`. |
| `allow_back_navigation` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `allow_back_navigation` field stored on `mock_assessment_attempts`. |
| `total_questions` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_questions` field stored on `mock_assessment_attempts`. |
| `total_correct` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_correct` field stored on `mock_assessment_attempts`. |
| `overall_score_pct` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `overall_score_pct` field stored on `mock_assessment_attempts`. |
| `total_time_used_seconds` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_time_used_seconds` field stored on `mock_assessment_attempts`. |
| `section_summary_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `section_summary_json` field stored on `mock_assessment_attempts`. |
| `results_json` | `TEXT` | `NOT NULL, DEFAULT '{}'` | NO | `'{}'` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `started_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `started_at` field stored on `mock_assessment_attempts`. |
| `submitted_at` | `TIMESTAMP` | — | YES | — |  | No | — | `submitted_at` field stored on `mock_assessment_attempts`. |

- **Foreign Keys:** None
- **Indexes:** `idx_mock_assess_student` (student_id, submitted_at; c); `sqlite_autoindex_mock_assessment_attempts_1` (id; UNIQUE pk)

## mock_interview_scorecards

Stores `mock_interview_scorecards` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `mock_interview_scorecards`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `problem_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `problem_title` field stored on `mock_interview_scorecards`. |
| `topic_tag` | `TEXT` | `NOT NULL, DEFAULT 'DSA & Algorithms'` | NO | `'DSA & Algorithms'` |  | No | — | `topic_tag` field stored on `mock_interview_scorecards`. |
| `evaluator_mode` | `TEXT` | `NOT NULL, DEFAULT 'Self-Evaluation'` | NO | `'Self-Evaluation'` |  | No | — | `evaluator_mode` field stored on `mock_interview_scorecards`. |
| `evaluator_name` | `TEXT` | `NOT NULL, DEFAULT 'Candidate'` | NO | `'Candidate'` |  | No | — | `evaluator_name` field stored on `mock_interview_scorecards`. |
| `scores_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `scores_json` field stored on `mock_interview_scorecards`. |
| `weighted_score_5` | `REAL` | `NOT NULL` | NO | — |  | No | — | `weighted_score_5` field stored on `mock_interview_scorecards`. |
| `readiness_pct` | `REAL` | `NOT NULL` | NO | — |  | No | — | `readiness_pct` field stored on `mock_interview_scorecards`. |
| `verdict_label` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `verdict_label` field stored on `mock_interview_scorecards`. |
| `weakest_dimension` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `weakest_dimension` field stored on `mock_interview_scorecards`. |
| `strengths_note` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `strengths_note` field stored on `mock_interview_scorecards`. |
| `action_items` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `action_items` field stored on `mock_interview_scorecards`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_mock_rubric_user` (user_id, created_at; c); `sqlite_autoindex_mock_interview_scorecards_1` (id; UNIQUE pk)

## multi_role_comparisons

Stores `multi_role_comparisons` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `multi_role_comparisons`. |
| `student_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resume_snippet` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `roles_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `roles_json` field stored on `multi_role_comparisons`. |
| `comparison_results_json` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_role_comp_student` (student_id; c); `sqlite_autoindex_multi_role_comparisons_1` (id; UNIQUE pk)

## notification_delivery_logs

Stores `notification_delivery_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `notification_delivery_logs`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `channel` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `channel` field stored on `notification_delivery_logs`. |
| `masked_recipient` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `masked_recipient` field stored on `notification_delivery_logs`. |
| `template_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `template_name` field stored on `notification_delivery_logs`. |
| `subject` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `subject` field stored on `notification_delivery_logs`. |
| `status` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `status` field stored on `notification_delivery_logs`. |
| `error_summary` | `TEXT` | — | YES | — |  | No | — | `error_summary` field stored on `notification_delivery_logs`. |
| `dispatched_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `dispatched_at` field stored on `notification_delivery_logs`. |
| `latency_ms` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `latency_ms` field stored on `notification_delivery_logs`. |

- **Foreign Keys:** None
- **Indexes:** `idx_ndl_student_status` (student_id, status; c)

## onboarding_milestones

Stores `onboarding_milestones` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `onboarding_milestones`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `phase_key` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `phase_key` field stored on `onboarding_milestones`. |
| `phase_order` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `phase_order` field stored on `onboarding_milestones`. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `onboarding_milestones`. |
| `deliverable_hint` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `deliverable_hint` field stored on `onboarding_milestones`. |
| `impact_note` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `impact_note` field stored on `onboarding_milestones`. |
| `is_custom` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_custom` field stored on `onboarding_milestones`. |
| `completed` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `completed` field stored on `onboarding_milestones`. |
| `completed_at` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `completed_at` field stored on `onboarding_milestones`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_onboarding_user` (user_id, phase_key, created_at; c); `idx_onboarding_user_phase` (user_id, phase_order; c); `sqlite_autoindex_onboarding_milestones_1` (id; UNIQUE pk)

## open_source_checklist_progress

Stores `open_source_checklist_progress` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `item_id` | `TEXT` | `PRIMARY KEY, NOT NULL` | NO | — | YES | No | — | Primary key for `open_source_checklist_progress`. |
| `completed` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `completed` field stored on `open_source_checklist_progress`. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_open_source_checklist_progress_1` (student_id, item_id; UNIQUE pk)

## output_prediction_attempts

Stores `output_prediction_attempts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `output_prediction_attempts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_id` field stored on `output_prediction_attempts`. |
| `language` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `language` field stored on `output_prediction_attempts`. |
| `topic` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic` field stored on `output_prediction_attempts`. |
| `difficulty` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `difficulty` field stored on `output_prediction_attempts`. |
| `submitted_answer` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `submitted_answer` field stored on `output_prediction_attempts`. |
| `is_correct` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_correct` field stored on `output_prediction_attempts`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_output_pred_student_created` (student_id, created_at; c); `idx_output_pred_student_topic` (student_id, topic; c); `sqlite_autoindex_output_prediction_attempts_1` (id; UNIQUE pk)

## password_reset_tokens

Short-lived tokens issued for self-service password resets.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `password_reset_tokens`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `token_hash` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `expires_at` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `password_reset_tokens`. |
| `used_at` | `INTEGER` | `DEFAULT NULL` | YES | `NULL` |  | No | — | `used_at` field stored on `password_reset_tokens`. |
| `created_at` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_pwd_reset_tokens` (token_hash; c); `sqlite_autoindex_password_reset_tokens_2` (token_hash; UNIQUE u); `sqlite_autoindex_password_reset_tokens_1` (id; UNIQUE pk)

## peer_accountability_groups

Stores `peer_accountability_groups` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `peer_accountability_groups`. |
| `name` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `description` | `TEXT` | — | YES | — |  | No | — | `description` field stored on `peer_accountability_groups`. |
| `creator_student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `invite_code` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | No | — | `invite_code` field stored on `peer_accountability_groups`. |
| `is_private` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `is_private` field stored on `peer_accountability_groups`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_peer_groups_creator` (creator_student_id; c); `idx_peer_groups_invite` (invite_code; c); `sqlite_autoindex_peer_accountability_groups_2` (invite_code; UNIQUE u); `sqlite_autoindex_peer_accountability_groups_1` (id; UNIQUE pk)

## peer_feedback_requests

Stores `peer_feedback_requests` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `peer_feedback_requests`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `session_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `session_id` field stored on `peer_feedback_requests`. |
| `share_token` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `role_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_title` field stored on `peer_feedback_requests`. |
| `question_count` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `question_count` field stored on `peer_feedback_requests`. |
| `sanitized_transcript` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `status` | `TEXT` | `DEFAULT 'active'` | YES | `'active'` |  | No | — | `status` field stored on `peer_feedback_requests`. |
| `expires_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `peer_feedback_requests`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_pfr_token` (share_token; c); `sqlite_autoindex_peer_feedback_requests_1` (share_token; UNIQUE u)

## peer_feedback_submissions

Stores `peer_feedback_submissions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `peer_feedback_submissions`. |
| `share_token` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `peer_user_id` | `TEXT` | — | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `technical_rating` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `technical_rating` field stored on `peer_feedback_submissions`. |
| `communication_rating` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `communication_rating` field stored on `peer_feedback_submissions`. |
| `conciseness_rating` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `conciseness_rating` field stored on `peer_feedback_submissions`. |
| `positive_feedback` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `positive_feedback` field stored on `peer_feedback_submissions`. |
| `constructive_critique` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `constructive_critique` field stored on `peer_feedback_submissions`. |
| `submitted_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `peer_feedback_submissions`. |

- **Foreign Keys:** None
- **Indexes:** `idx_pfs_token` (share_token; c)

## peer_group_goals

Stores `peer_group_goals` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `peer_group_goals`. |
| `group_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> peer_accountability_groups.id` | NO | — |  | No | — | References `peer_accountability_groups.id`. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `peer_group_goals`. |
| `category` | `TEXT` | `NOT NULL, DEFAULT 'general'` | NO | `'general'` |  | No | — | `category` field stored on `peer_group_goals`. |
| `target_count` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `target_count` field stored on `peer_group_goals`. |
| `target_date` | `TEXT` | — | YES | — |  | No | — | `target_date` field stored on `peer_group_goals`. |
| `description` | `TEXT` | — | YES | — |  | No | — | `description` field stored on `peer_group_goals`. |
| `created_by_student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `group_id` -> `peer_accountability_groups(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_peer_goals_group` (group_id; c); `sqlite_autoindex_peer_group_goals_1` (id; UNIQUE pk)

## peer_group_member_progress

Stores `peer_group_member_progress` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `peer_group_member_progress`. |
| `goal_id` | `TEXT` | `NOT NULL, UNIQUE (goal_id, student_id), FOREIGN KEY -> peer_group_goals.id` | NO | — |  | No | — | References `peer_group_goals.id`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (goal_id, student_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `completed_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `completed_count` field stored on `peer_group_member_progress`. |
| `is_completed` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_completed` field stored on `peer_group_member_progress`. |
| `completed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `completed_at` field stored on `peer_group_member_progress`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `goal_id` -> `peer_group_goals(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_peer_progress_goal_student` (goal_id, student_id; c); `idx_peer_progress_student` (student_id; c); `sqlite_autoindex_peer_group_member_progress_2` (goal_id, student_id; UNIQUE u); `sqlite_autoindex_peer_group_member_progress_1` (id; UNIQUE pk)

## peer_group_members

Stores `peer_group_members` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `peer_group_members`. |
| `group_id` | `TEXT` | `NOT NULL, UNIQUE (group_id, student_id), FOREIGN KEY -> peer_accountability_groups.id` | NO | — |  | No | — | References `peer_accountability_groups.id`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (group_id, student_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `display_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `display_name` field stored on `peer_group_members`. |
| `role` | `TEXT` | `NOT NULL, DEFAULT 'member'` | NO | `'member'` |  | No | — | `role` field stored on `peer_group_members`. |
| `share_progress` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `share_progress` field stored on `peer_group_members`. |
| `joined_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `joined_at` field stored on `peer_group_members`. |

- **Foreign Keys:** `group_id` -> `peer_accountability_groups(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_peer_members_group` (group_id; c); `idx_peer_members_student` (student_id; c); `sqlite_autoindex_peer_group_members_2` (group_id, student_id; UNIQUE u); `sqlite_autoindex_peer_group_members_1` (id; UNIQUE pk)

## peer_mock_scorecards

Stores `peer_mock_scorecards` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `peer_mock_scorecards`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `interviewee_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `interviewee_name` field stored on `peer_mock_scorecards`. |
| `interviewer_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `interviewer_name` field stored on `peer_mock_scorecards`. |
| `problem_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `problem_title` field stored on `peer_mock_scorecards`. |
| `round_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `round_type` field stored on `peer_mock_scorecards`. |
| `session_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `session_date` field stored on `peer_mock_scorecards`. |
| `ratings_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `ratings_json` field stored on `peer_mock_scorecards`. |
| `strengths` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `strengths` field stored on `peer_mock_scorecards`. |
| `action_items` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `action_items` field stored on `peer_mock_scorecards`. |
| `total_score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `total_score` field stored on `peer_mock_scorecards`. |
| `max_score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `max_score` field stored on `peer_mock_scorecards`. |
| `readiness_band` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `readiness_band` field stored on `peer_mock_scorecards`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_peer_mock_scorecards_user` (user_id; c); `sqlite_autoindex_peer_mock_scorecards_1` (id; UNIQUE pk)

## pending_email_changes

Pending email change requests holding confirmation and security cancellation tokens before confirmation.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `pending_email_changes`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `old_email` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Contact Info) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `new_email` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Contact Info) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `token_hash` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `cancel_token_hash` | `TEXT` | — | YES | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `expires_at` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `pending_email_changes`. |
| `used_at` | `INTEGER` | — | YES | — |  | No | — | `used_at` field stored on `pending_email_changes`. |
| `reverted_at` | `INTEGER` | — | YES | — |  | No | — | `reverted_at` field stored on `pending_email_changes`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_pec_cancel_token` (cancel_token_hash; c); `idx_pec_token` (token_hash; c); `idx_pec_user` (user_id; c); `sqlite_autoindex_pending_email_changes_1` (token_hash; UNIQUE u)

## phone_screening_progress

Stores per-student quiet-call pre-flight checklist progress and latest 5-minute phone screening simulation summary.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating phone screening checklist and session state. |
| `checklist_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `checklist_json` field stored on `phone_screening_progress`. |
| `last_session_json` | `TEXT` | `NOT NULL, DEFAULT '{}'` | NO | `'{}'` |  | No | — | `last_session_json` field stored on `phone_screening_progress`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_phone_screening_progress_1` (student_id; UNIQUE pk)
- **Table Checks:** `checklist_json TEXT NOT NULL DEFAULT '[]'`

## placement_activity_timeline

Stores `placement_activity_timeline` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `placement_activity_timeline`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `placement_activity_timeline`. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `placement_activity_timeline`. |
| `description` | `TEXT` | — | YES | — |  | No | — | `description` field stored on `placement_activity_timeline`. |
| `event_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `event_date` field stored on `placement_activity_timeline`. |
| `timestamp` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `metadata_json` | `TEXT` | `DEFAULT '{}'` | YES | `'{}'` |  | No | — | `metadata_json` field stored on `placement_activity_timeline`. |
| `is_milestone` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_milestone` field stored on `placement_activity_timeline`. |

- **Foreign Keys:** None
- **Indexes:** `idx_placement_timeline_category` (student_id, category, event_date; c); `idx_placement_timeline_student` (student_id, event_date; c); `sqlite_autoindex_placement_activity_timeline_1` (id; UNIQUE pk)

## placement_applications

Stores `placement_applications` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `placement_applications`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company` field stored on `placement_applications`. |
| `role` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role` field stored on `placement_applications`. |
| `link` | `TEXT` | — | YES | — |  | No | — | `link` field stored on `placement_applications`. |
| `deadline` | `TEXT` | — | YES | — |  | No | — | `deadline` field stored on `placement_applications`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'saved'` | NO | `'saved'` |  | No | — | `status` field stored on `placement_applications`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `archived_at` | `TEXT` | — | YES | — |  | No | — | `archived_at` field stored on `placement_applications`. |
| `archived_season` | `TEXT` | — | YES | — |  | No | — | `archived_season` field stored on `placement_applications`. |
| `rollover_id` | `TEXT` | — | YES | — |  | No | — | `rollover_id` field stored on `placement_applications`. |

- **Foreign Keys:** None
- **Indexes:** `idx_placement_apps_user` (user_id; c); `sqlite_autoindex_placement_applications_1` (id; UNIQUE pk)

## placement_cell_batches

Stores `placement_cell_batches` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `placement_cell_batches`. |
| `batch_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `batch_name` field stored on `placement_cell_batches`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'pending'` | NO | `'pending'` |  | No | — | `status` field stored on `placement_cell_batches`. |
| `consent_confirmed` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `consent_confirmed` field stored on `placement_cell_batches`. |
| `total_files` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_files` field stored on `placement_cell_batches`. |
| `processed_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `processed_count` field stored on `placement_cell_batches`. |
| `failed_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `failed_count` field stored on `placement_cell_batches`. |
| `average_score` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | No | — | `average_score` field stored on `placement_cell_batches`. |
| `score_distribution` | `TEXT` | — | YES | — |  | No | — | `score_distribution` field stored on `placement_cell_batches`. |
| `common_missing_skills` | `TEXT` | — | YES | — |  | No | — | `common_missing_skills` field stored on `placement_cell_batches`. |
| `failed_files` | `TEXT` | — | YES | — |  | No | — | `failed_files` field stored on `placement_cell_batches`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `completed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `completed_at` field stored on `placement_cell_batches`. |

- **Foreign Keys:** None
- **Indexes:** `idx_pcb_created_at` (created_at; c); `sqlite_autoindex_placement_cell_batches_1` (id; UNIQUE pk)

## placement_document_vault

Stores `placement_document_vault` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `placement_document_vault`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `placement_document_vault`. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `placement_document_vault`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'pending'` | NO | `'pending'` |  | No | — | `status` field stored on `placement_document_vault`. |
| `requirement_note` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `requirement_note` field stored on `placement_document_vault`. |
| `is_custom` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_custom` field stored on `placement_document_vault`. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_placement_doc_vault_user` (user_id; c); `sqlite_autoindex_placement_document_vault_1` (id; UNIQUE pk)

## placement_events

Stores `placement_events` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `placement_events`. |
| `student_code` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `student_code` field stored on `placement_events`. |
| `drive_tag` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `drive_tag` field stored on `placement_events`. |
| `score` | `REAL` | `NOT NULL` | NO | — |  | No | — | `score` field stored on `placement_events`. |

- **Foreign Keys:** None
- **Indexes:** `idx_placement_events_drive` (drive_tag; c)

## placement_qa_answers

Peer/senior answers posted on Placement Q&A questions with accepted-answer and moderation tracking.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `placement_qa_answers`. |
| `question_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> placement_qa_questions.id` | NO | — |  | No | — | References `placement_qa_questions.id`. |
| `author_user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Account ID of the student or senior who answered the placement doubt. |
| `author_label` | `TEXT` | `NOT NULL, DEFAULT 'Peer'` | NO | `'Peer'` |  | No | — | `author_label` field stored on `placement_qa_answers`. |
| `body` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `body` field stored on `placement_qa_answers`. |
| `upvote_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `upvote_count` field stored on `placement_qa_answers`. |
| `is_accepted` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_accepted` field stored on `placement_qa_answers`. |
| `is_reported` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_reported` field stored on `placement_qa_answers`. |
| `report_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `report_count` field stored on `placement_qa_answers`. |
| `moderation_status` | `TEXT` | `NOT NULL, DEFAULT 'approved'` | NO | `'approved'` |  | No | — | `moderation_status` field stored on `placement_qa_answers`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `question_id` -> `placement_qa_questions(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_qa_answers_question` (question_id, is_accepted, upvote_count, created_at; c); `sqlite_autoindex_placement_qa_answers_1` (id; UNIQUE pk)

## placement_qa_questions

Community placement doubt questions posted by signed-in students with company/round/topic tags and moderation state.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `placement_qa_questions`. |
| `author_user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Account ID of the student who asked the placement doubt. |
| `author_label` | `TEXT` | `NOT NULL, DEFAULT 'Student'` | NO | `'Student'` |  | No | — | `author_label` field stored on `placement_qa_questions`. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `placement_qa_questions`. |
| `body` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `body` field stored on `placement_qa_questions`. |
| `company_tag` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `company_tag` field stored on `placement_qa_questions`. |
| `round_tag` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `round_tag` field stored on `placement_qa_questions`. |
| `topic_tag` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `topic_tag` field stored on `placement_qa_questions`. |
| `upvote_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `upvote_count` field stored on `placement_qa_questions`. |
| `answer_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `answer_count` field stored on `placement_qa_questions`. |
| `accepted_answer_id` | `TEXT` | — | YES | — |  | No | — | `accepted_answer_id` field stored on `placement_qa_questions`. |
| `is_reported` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_reported` field stored on `placement_qa_questions`. |
| `report_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `report_count` field stored on `placement_qa_questions`. |
| `moderation_status` | `TEXT` | `NOT NULL, DEFAULT 'approved'` | NO | `'approved'` |  | No | — | `moderation_status` field stored on `placement_qa_questions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_qa_questions_created` (moderation_status, created_at; c); `idx_qa_questions_tags` (company_tag, round_tag, topic_tag; c); `idx_qa_questions_votes` (moderation_status, upvote_count, created_at; c); `sqlite_autoindex_placement_qa_questions_1` (id; UNIQUE pk)

## placement_qa_reports

Abuse/misleading-content moderation reports filed by students against Placement Q&A posts.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `placement_qa_reports`. |
| `target_type` | `TEXT` | `NOT NULL, UNIQUE (target_type, target_id, reporter_user_id)` | NO | — |  | No | — | `target_type` field stored on `placement_qa_reports`. |
| `target_id` | `TEXT` | `NOT NULL, UNIQUE (target_type, target_id, reporter_user_id)` | NO | — |  | No | — | `target_id` field stored on `placement_qa_reports`. |
| `reporter_user_id` | `TEXT` | `NOT NULL, UNIQUE (target_type, target_id, reporter_user_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Account ID of the student who submitted a moderation report. |
| `reason` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `reason` field stored on `placement_qa_reports`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'open'` | NO | `'open'` |  | No | — | `status` field stored on `placement_qa_reports`. |
| `reviewed_by` | `TEXT` | — | YES | — |  | No | — | `reviewed_by` field stored on `placement_qa_reports`. |
| `reviewed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `reviewed_at` field stored on `placement_qa_reports`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_qa_reports_status` (status, created_at; c); `sqlite_autoindex_placement_qa_reports_2` (target_type, target_id, reporter_user_id; UNIQUE u); `sqlite_autoindex_placement_qa_reports_1` (id; UNIQUE pk)

## placement_qa_votes

Per-user upvote records preventing duplicate votes on Placement Q&A questions and answers.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `placement_qa_votes`. |
| `target_type` | `TEXT` | `NOT NULL, UNIQUE (target_type, target_id, voter_user_id)` | NO | — |  | No | — | `target_type` field stored on `placement_qa_votes`. |
| `target_id` | `TEXT` | `NOT NULL, UNIQUE (target_type, target_id, voter_user_id)` | NO | — |  | No | — | `target_id` field stored on `placement_qa_votes`. |
| `voter_user_id` | `TEXT` | `NOT NULL, UNIQUE (target_type, target_id, voter_user_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Account ID of the user who cast an upvote (enforces single vote per post). |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_qa_votes_target` (target_type, target_id; c); `sqlite_autoindex_placement_qa_votes_2` (target_type, target_id, voter_user_id; UNIQUE u); `sqlite_autoindex_placement_qa_votes_1` (id; UNIQUE pk)

## preparation_activity_log

Stores `preparation_activity_log` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `preparation_activity_log`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, activity_date, activity_type)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `activity_date` | `TEXT` | `NOT NULL, UNIQUE (student_id, activity_date, activity_type)` | NO | — |  | No | — | `activity_date` field stored on `preparation_activity_log`. |
| `activity_type` | `TEXT` | `NOT NULL, UNIQUE (student_id, activity_date, activity_type)` | NO | — |  | No | — | `activity_type` field stored on `preparation_activity_log`. |
| `metadata_json` | `TEXT` | `DEFAULT '{}'` | YES | `'{}'` |  | No | — | `metadata_json` field stored on `preparation_activity_log`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_prep_act_activity_type` (student_id, activity_type; c); `idx_prep_act_student_created` (student_id, created_at; c); `idx_prep_act_student_date` (student_id, activity_date; c); `idx_prep_act_student_date_desc` (student_id, activity_date, created_at; c); `sqlite_autoindex_preparation_activity_log_2` (student_id, activity_date, activity_type; UNIQUE u); `sqlite_autoindex_preparation_activity_log_1` (id; UNIQUE pk)

## preparation_calendar_events

Stores `preparation_calendar_events` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `preparation_calendar_events`. |
| `student_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `preparation_calendar_events`. |
| `event_type` | `TEXT` | `NOT NULL, DEFAULT 'preparation'` | NO | `'preparation'` |  | No | — | `event_type` field stored on `preparation_calendar_events`. |
| `event_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `event_date` field stored on `preparation_calendar_events`. |
| `event_time` | `TEXT` | — | YES | — |  | No | — | `event_time` field stored on `preparation_calendar_events`. |
| `company_name` | `TEXT` | — | YES | — |  | No | — | `company_name` field stored on `preparation_calendar_events`. |
| `description` | `TEXT` | — | YES | — |  | No | — | `description` field stored on `preparation_calendar_events`. |
| `priority` | `TEXT` | `NOT NULL, DEFAULT 'Medium'` | NO | `'Medium'` |  | No | — | `priority` field stored on `preparation_calendar_events`. |
| `completed` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `completed` field stored on `preparation_calendar_events`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `start_at_utc` | `TEXT` | — | YES | — |  | No | — | `start_at_utc` field stored on `preparation_calendar_events`. |
| `end_at_utc` | `TEXT` | — | YES | — |  | No | — | `end_at_utc` field stored on `preparation_calendar_events`. |
| `duration_minutes` | `INTEGER` | `DEFAULT 60` | YES | `60` |  | No | — | `duration_minutes` field stored on `preparation_calendar_events`. |
| `source_timezone` | `TEXT` | `DEFAULT 'UTC'` | YES | `'UTC'` |  | No | — | `source_timezone` field stored on `preparation_calendar_events`. |
| `archived_at` | `TEXT` | — | YES | — |  | No | — | `archived_at` field stored on `preparation_calendar_events`. |
| `archived_season` | `TEXT` | — | YES | — |  | No | — | `archived_season` field stored on `preparation_calendar_events`. |
| `rollover_id` | `TEXT` | — | YES | — |  | No | — | `rollover_id` field stored on `preparation_calendar_events`. |

- **Foreign Keys:** None
- **Indexes:** `idx_calendar_student_completed` (student_id, completed, event_date; c); `idx_calendar_student_date` (student_id, event_date; c); `sqlite_autoindex_preparation_calendar_events_1` (id; UNIQUE pk)

## preparation_goals

Stores `preparation_goals` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `preparation_goals`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `goal_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `goal_title` field stored on `preparation_goals`. |
| `target_role` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_date` | `DATE` | `NOT NULL` | NO | — |  | No | — | `target_date` field stored on `preparation_goals`. |
| `target_coding_problems` | `INTEGER` | `DEFAULT 50` | YES | `50` |  | No | — | `target_coding_problems` field stored on `preparation_goals`. |
| `completed_coding_problems` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `completed_coding_problems` field stored on `preparation_goals`. |
| `target_mock_interviews` | `INTEGER` | `DEFAULT 5` | YES | `5` |  | No | — | `target_mock_interviews` field stored on `preparation_goals`. |
| `completed_mock_interviews` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `completed_mock_interviews` field stored on `preparation_goals`. |
| `resume_completed` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `resume_completed` field stored on `preparation_goals`. |
| `status` | `TEXT` | `DEFAULT 'ACTIVE'` | YES | `'ACTIVE'` |  | No | — | `status` field stored on `preparation_goals`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_prep_goal_student_status` (student_id, status; c)

## preparation_snapshots

Stores `preparation_snapshots` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `preparation_snapshots`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `label` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `label` field stored on `preparation_snapshots`. |
| `ats_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `ats_score` field stored on `preparation_snapshots`. |
| `coding_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `coding_score` field stored on `preparation_snapshots`. |
| `interview_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `interview_score` field stored on `preparation_snapshots`. |
| `skill_gaps_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `skill_gaps_count` field stored on `preparation_snapshots`. |
| `matched_skills_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `matched_skills_count` field stored on `preparation_snapshots`. |
| `snapshot_data` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `snapshot_data` field stored on `preparation_snapshots`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_snapshots_student` (student_id; c); `sqlite_autoindex_preparation_snapshots_1` (id; UNIQUE pk)

## public_portfolio_reports

Stores `public_portfolio_reports` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `public_portfolio_reports`. |
| `portfolio_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `portfolio_id` field stored on `public_portfolio_reports`. |
| `slug` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `slug` field stored on `public_portfolio_reports`. |
| `reason` | `TEXT` | `NOT NULL, DEFAULT 'inappropriate'` | NO | `'inappropriate'` |  | No | — | `reason` field stored on `public_portfolio_reports`. |
| `details` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `details` field stored on `public_portfolio_reports`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_portfolio_reports_pid` (portfolio_id, created_at; c); `sqlite_autoindex_public_portfolio_reports_1` (id; UNIQUE pk)

## public_portfolios

Stores `public_portfolios` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `public_portfolios`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `slug` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | No | — | `slug` field stored on `public_portfolios`. |
| `is_published` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_published` field stored on `public_portfolios`. |
| `allow_indexing` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `allow_indexing` field stored on `public_portfolios`. |
| `show_name` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `show_name` field stored on `public_portfolios`. |
| `show_headline` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `show_skills` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `show_skills` field stored on `public_portfolios`. |
| `show_projects` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `show_projects` field stored on `public_portfolios`. |
| `show_achievements` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `show_achievements` field stored on `public_portfolios`. |
| `show_contact` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `show_contact` field stored on `public_portfolios`. |
| `display_name` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `display_name` field stored on `public_portfolios`. |
| `headline` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `skills_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `projects_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `projects_json` field stored on `public_portfolios`. |
| `achievements_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `achievements_json` field stored on `public_portfolios`. |
| `contact_email` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `contact_links_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `contact_links_json` field stored on `public_portfolios`. |
| `published_at` | `TIMESTAMP` | — | YES | — |  | No | — | `published_at` field stored on `public_portfolios`. |
| `unpublished_at` | `TIMESTAMP` | — | YES | — |  | No | — | `unpublished_at` field stored on `public_portfolios`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_public_portfolios_slug` (slug; UNIQUE c); `idx_public_portfolios_student` (student_id; UNIQUE c); `sqlite_autoindex_public_portfolios_2` (student_id; UNIQUE u); `sqlite_autoindex_public_portfolios_3` (slug; UNIQUE u); `sqlite_autoindex_public_portfolios_1` (id; UNIQUE pk)

## rate_limit_records

Stores `rate_limit_records` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `rate_key` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `rate_limit_records`. |
| `timestamps_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `timestamps_json` field stored on `rate_limit_records`. |
| `updated_at` | `REAL` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_rate_limit_records_1` (rate_key; UNIQUE pk)

## reading_comfort_preferences

Stores `reading_comfort_preferences` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `font_size_step` | `INTEGER` | `NOT NULL, DEFAULT 2` | NO | `2` |  | No | — | `font_size_step` field stored on `reading_comfort_preferences`. |
| `line_spacing` | `REAL` | `NOT NULL, DEFAULT 1.6` | NO | `1.6` |  | No | — | `line_spacing` field stored on `reading_comfort_preferences`. |
| `letter_spacing` | `REAL` | `NOT NULL, DEFAULT 0.0` | NO | `0.0` |  | No | — | `letter_spacing` field stored on `reading_comfort_preferences`. |
| `dyslexic_font` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `dyslexic_font` field stored on `reading_comfort_preferences`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_reading_comfort_preferences_1` (student_id; UNIQUE pk)

## recently_viewed_jobs

Stores `recently_viewed_jobs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `recently_viewed_jobs`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, job_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `job_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, job_id)` | NO | — |  | No | — | `job_id` field stored on `recently_viewed_jobs`. |
| `job_title` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `job_title` field stored on `recently_viewed_jobs`. |
| `company` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `company` field stored on `recently_viewed_jobs`. |
| `company_name` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `company_name` field stored on `recently_viewed_jobs`. |
| `role_title` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `role_title` field stored on `recently_viewed_jobs`. |
| `location` | `TEXT` | — | YES | — |  | No | — | `location` field stored on `recently_viewed_jobs`. |
| `salary` | `TEXT` | — | YES | — |  | No | — | `salary` field stored on `recently_viewed_jobs`. |
| `salary_range` | `TEXT` | — | YES | — |  | No | — | `salary_range` field stored on `recently_viewed_jobs`. |
| `apply_url` | `TEXT` | — | YES | — |  | No | — | `apply_url` field stored on `recently_viewed_jobs`. |
| `experience_level` | `TEXT` | — | YES | — |  | No | — | `experience_level` field stored on `recently_viewed_jobs`. |
| `match_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `match_score` field stored on `recently_viewed_jobs`. |
| `source_url` | `TEXT` | — | YES | — |  | No | — | `source_url` field stored on `recently_viewed_jobs`. |
| `viewed_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `viewed_at` field stored on `recently_viewed_jobs`. |

- **Foreign Keys:** None
- **Indexes:** `idx_viewed_jobs_student` (student_id, viewed_at; c); `sqlite_autoindex_recently_viewed_jobs_2` (student_id, job_id; UNIQUE u); `sqlite_autoindex_recently_viewed_jobs_1` (id; UNIQUE pk)

## recommendation_dismissals

Stores `recommendation_dismissals` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `recommendation_dismissals`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, recommendation_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `recommendation_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, recommendation_id)` | NO | — |  | No | — | `recommendation_id` field stored on `recommendation_dismissals`. |
| `recommendation_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `recommendation_type` field stored on `recommendation_dismissals`. |
| `recommendation_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `recommendation_title` field stored on `recommendation_dismissals`. |
| `reason` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `reason` field stored on `recommendation_dismissals`. |
| `custom_notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `dismissed_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `dismissed_at` field stored on `recommendation_dismissals`. |

- **Foreign Keys:** None
- **Indexes:** `idx_rec_dismiss_student` (student_id; c); `idx_rec_dismiss_type` (recommendation_type; c); `sqlite_autoindex_recommendation_dismissals_1` (student_id, recommendation_id; UNIQUE u)

## recruiter_contacts

Stores `recruiter_contacts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `recruiter_contacts`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `recruiter_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `recruiter_name` field stored on `recruiter_contacts`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `recruiter_contacts`. |
| `email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `phone` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Telephone number or direct contact information supplied by user. |
| `linkedin_url` | `TEXT` | — | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| `role_or_department` | `TEXT` | `DEFAULT 'Talent Acquisition'` | YES | `'Talent Acquisition'` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `last_contacted_date` | `TEXT` | — | YES | — |  | No | — | `last_contacted_date` field stored on `recruiter_contacts`. |
| `next_followup_date` | `TEXT` | — | YES | — |  | No | — | `next_followup_date` field stored on `recruiter_contacts`. |
| `interaction_channel` | `TEXT` | `DEFAULT 'LinkedIn'` | YES | `'LinkedIn'` |  | No | — | `interaction_channel` field stored on `recruiter_contacts`. |
| `status` | `TEXT` | `DEFAULT 'awaiting_reply'` | YES | `'awaiting_reply'` |  | No | — | `status` field stored on `recruiter_contacts`. |
| `notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_rc_user` (user_id, next_followup_date; c)

## referral_contacts

Stores `referral_contacts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `referral_contacts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `name` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `role` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `role` field stored on `referral_contacts`. |
| `company` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company` field stored on `referral_contacts`. |
| `source` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `source` field stored on `referral_contacts`. |
| `contact_link` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `contact_link` field stored on `referral_contacts`. |
| `outreach_status` | `TEXT` | `NOT NULL, DEFAULT 'planned'` | NO | `'planned'` |  | No | — | `outreach_status` field stored on `referral_contacts`. |
| `next_follow_up_date` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `next_follow_up_date` field stored on `referral_contacts`. |
| `application_id` | `TEXT` | `FOREIGN KEY -> job_applications.id` | YES | — |  | No | — | References `job_applications.id`. |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** `application_id` -> `job_applications(id)` (ON UPDATE NO ACTION, ON DELETE SET NULL)
- **Indexes:** `idx_referral_contacts_app` (student_id, application_id; c); `idx_referral_contacts_followup` (student_id, next_follow_up_date; c); `idx_referral_contacts_owner` (student_id, company; c); `sqlite_autoindex_referral_contacts_1` (id; UNIQUE pk)

## referral_outreach

Stores `referral_outreach` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `referral_outreach`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `referrer_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `referrer_name` field stored on `referral_outreach`. |
| `company` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company` field stored on `referral_outreach`. |
| `role` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role` field stored on `referral_outreach`. |
| `job_id` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `job_id` field stored on `referral_outreach`. |
| `outreach_date` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `outreach_date` field stored on `referral_outreach`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'drafted'` | NO | `'drafted'` |  | No | — | `status` field stored on `referral_outreach`. |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_referral_outreach_user` (user_id; c); `sqlite_autoindex_referral_outreach_1` (id; UNIQUE pk)

## request_performance_metrics

Stores `request_performance_metrics` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `request_performance_metrics`. |
| `timestamp` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `method` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `method` field stored on `request_performance_metrics`. |
| `endpoint` | `TEXT` | — | YES | — |  | No | — | `endpoint` field stored on `request_performance_metrics`. |
| `path` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `path` field stored on `request_performance_metrics`. |
| `status_code` | `INTEGER` | `DEFAULT 200` | YES | `200` |  | No | — | `status_code` field stored on `request_performance_metrics`. |
| `duration_ms` | `REAL` | `NOT NULL` | NO | — |  | No | — | `duration_ms` field stored on `request_performance_metrics`. |
| `db_duration_ms` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | No | — | `db_duration_ms` field stored on `request_performance_metrics`. |
| `db_query_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `db_query_count` field stored on `request_performance_metrics`. |
| `ai_duration_ms` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | No | — | `ai_duration_ms` field stored on `request_performance_metrics`. |
| `ai_call_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `ai_call_count` field stored on `request_performance_metrics`. |
| `file_duration_ms` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | No | — | `file_duration_ms` field stored on `request_performance_metrics`. |
| `file_op_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `file_op_count` field stored on `request_performance_metrics`. |
| `render_duration_ms` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | No | — | `render_duration_ms` field stored on `request_performance_metrics`. |
| `is_slow` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_slow` field stored on `request_performance_metrics`. |
| `primary_bottleneck` | `TEXT` | `NOT NULL, DEFAULT 'application'` | NO | `'application'` |  | No | — | `primary_bottleneck` field stored on `request_performance_metrics`. |

- **Foreign Keys:** None
- **Indexes:** `idx_perf_bottleneck` (primary_bottleneck; c); `idx_perf_duration` (duration_ms; c); `idx_perf_endpoint` (endpoint; c); `idx_perf_is_slow` (is_slow; c); `idx_perf_timestamp` (timestamp; c); `sqlite_autoindex_request_performance_metrics_1` (id; UNIQUE pk)

## resume_tailoring_checklist_state

Stores `resume_tailoring_checklist_state` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `resume_tailoring_checklist_state`. |
| `analysis_id` | `TEXT` | `NOT NULL, UNIQUE (analysis_id, item_id)` | NO | — |  | No | — | `analysis_id` field stored on `resume_tailoring_checklist_state`. |
| `item_id` | `TEXT` | `NOT NULL, UNIQUE (analysis_id, item_id)` | NO | — |  | No | — | `item_id` field stored on `resume_tailoring_checklist_state`. |
| `student_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `is_completed` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `is_completed` field stored on `resume_tailoring_checklist_state`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_tailoring_chk_analysis` (analysis_id; c); `sqlite_autoindex_resume_tailoring_checklist_state_2` (analysis_id, item_id; UNIQUE u); `sqlite_autoindex_resume_tailoring_checklist_state_1` (id; UNIQUE pk)

## resume_upload_fingerprints

Stores `resume_upload_fingerprints` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `resume_upload_fingerprints`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `filename` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `filename` field stored on `resume_upload_fingerprints`. |
| `file_size` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `file_size` field stored on `resume_upload_fingerprints`. |
| `sha256_hash` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `sha256_hash` field stored on `resume_upload_fingerprints`. |
| `content_fingerprint` | `TEXT` | — | YES | — |  | No | — | `content_fingerprint` field stored on `resume_upload_fingerprints`. |
| `uploaded_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `uploaded_at` field stored on `resume_upload_fingerprints`. |

- **Foreign Keys:** None
- **Indexes:** `idx_resume_fp_student_hash` (student_id, sha256_hash; c)

## resume_version_custom_labels

Stores `resume_version_custom_labels` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `resume_version_custom_labels`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, resume_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resume_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, resume_id)` | NO | — |  | No | — | `resume_id` field stored on `resume_version_custom_labels`. |
| `custom_label` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `custom_label` field stored on `resume_version_custom_labels`. |
| `color_tag` | `TEXT` | `DEFAULT 'primary'` | YES | `'primary'` |  | No | — | `color_tag` field stored on `resume_version_custom_labels`. |
| `change_notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_rvcl_user` (user_id, resume_id; c); `sqlite_autoindex_resume_version_custom_labels_1` (user_id, resume_id; UNIQUE u)

## resume_versions

Stores `resume_versions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `resume_versions`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `version_label` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `version_label` field stored on `resume_versions`. |
| `target_company` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_role` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `resume_text` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `word_count` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `word_count` field stored on `resume_versions`. |
| `ats_score` | `REAL` | `NOT NULL` | NO | — |  | No | — | `ats_score` field stored on `resume_versions`. |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_resume_versions_user` (user_id, created_at; c); `sqlite_autoindex_resume_versions_1` (id; UNIQUE pk)

## roadmap_task_progress

Stores `roadmap_task_progress` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `roadmap_task_progress`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, task_key, scope, target_role, company_name)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `task_key` | `TEXT` | `NOT NULL, UNIQUE (student_id, task_key, scope, target_role, company_name)` | NO | — |  | No | — | `task_key` field stored on `roadmap_task_progress`. |
| `scope` | `TEXT` | `NOT NULL, UNIQUE (student_id, task_key, scope, target_role, company_name), DEFAULT 'role'` | NO | `'role'` |  | No | — | `scope` field stored on `roadmap_task_progress`. |
| `target_role` | `TEXT` | `NOT NULL, UNIQUE (student_id, task_key, scope, target_role, company_name), DEFAULT ''` | NO | `''` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `company_name` | `TEXT` | `NOT NULL, UNIQUE (student_id, task_key, scope, target_role, company_name), DEFAULT ''` | NO | `''` |  | No | — | `company_name` field stored on `roadmap_task_progress`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'not_started'` | NO | `'not_started'` |  | No | — | `status` field stored on `roadmap_task_progress`. |
| `skip_reason` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `skip_reason` field stored on `roadmap_task_progress`. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_roadmap_task_progress_1` (student_id, task_key, scope, target_role, company_name; UNIQUE u)

## saved_internships

Stores `saved_internships` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `saved_internships`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `internship_id` | `TEXT` | — | YES | — |  | No | — | `internship_id` field stored on `saved_internships`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `saved_internships`. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `saved_internships`. |
| `location` | `TEXT` | — | YES | — |  | No | — | `location` field stored on `saved_internships`. |
| `stipend` | `TEXT` | — | YES | — |  | No | — | `stipend` field stored on `saved_internships`. |
| `deadline` | `TEXT` | — | YES | — |  | No | — | `deadline` field stored on `saved_internships`. |
| `url` | `TEXT` | — | YES | — |  | No | — | `url` field stored on `saved_internships`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `saved_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `saved_at` field stored on `saved_internships`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_saved_internships_1` (id; UNIQUE pk)

## saved_job_descriptions

Stores `saved_job_descriptions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `saved_job_descriptions`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `saved_job_descriptions`. |
| `role_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_title` field stored on `saved_job_descriptions`. |
| `source` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `source` field stored on `saved_job_descriptions`. |
| `description` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `description` field stored on `saved_job_descriptions`. |
| `notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_saved_jd_student_company` (student_id, company_name; c); `idx_saved_jd_student_updated` (student_id, updated_at; c); `sqlite_autoindex_saved_job_descriptions_1` (id; UNIQUE pk)

## saved_question_explanations

Stores `saved_question_explanations` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `saved_question_explanations`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, question_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, question_id)` | NO | — |  | No | — | `question_id` field stored on `saved_question_explanations`. |
| `question_text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_text` field stored on `saved_question_explanations`. |
| `topic` | `TEXT` | `DEFAULT 'General'` | YES | `'General'` |  | No | — | `topic` field stored on `saved_question_explanations`. |
| `difficulty` | `TEXT` | `DEFAULT 'Intermediate'` | YES | `'Intermediate'` |  | No | — | `difficulty` field stored on `saved_question_explanations`. |
| `main_idea` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `main_idea` field stored on `saved_question_explanations`. |
| `key_technical_terms` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `key_technical_terms` field stored on `saved_question_explanations`. |
| `common_mistakes` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `common_mistakes` field stored on `saved_question_explanations`. |
| `example_structure` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `example_structure` field stored on `saved_question_explanations`. |
| `sample_answer` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `sample_answer` field stored on `saved_question_explanations`. |
| `related_questions` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `related_questions` field stored on `saved_question_explanations`. |
| `is_ai_generated` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `is_ai_generated` field stored on `saved_question_explanations`. |
| `is_custom_saved` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_custom_saved` field stored on `saved_question_explanations`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_sqe_user_qid` (user_id, question_id; c); `sqlite_autoindex_saved_question_explanations_1` (user_id, question_id; UNIQUE u)

## saved_scam_checks

Stores `saved_scam_checks` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `saved_scam_checks`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `message_preview` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `message_preview` field stored on `saved_scam_checks`. |
| `risk_level` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `risk_level` field stored on `saved_scam_checks`. |
| `risk_score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `risk_score` field stored on `saved_scam_checks`. |
| `flag_count` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `flag_count` field stored on `saved_scam_checks`. |
| `flags_summary` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `flags_summary` field stored on `saved_scam_checks`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_saved_scam_checks_1` (id; UNIQUE pk)

## schedule_conflict_acknowledgements

Stores `schedule_conflict_acknowledgements` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `schedule_conflict_acknowledgements`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, conflict_key)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `conflict_key` | `TEXT` | `NOT NULL, UNIQUE (student_id, conflict_key)` | NO | — |  | No | — | `conflict_key` field stored on `schedule_conflict_acknowledgements`. |
| `event_a_key` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `event_a_key` field stored on `schedule_conflict_acknowledgements`. |
| `event_b_key` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `event_b_key` field stored on `schedule_conflict_acknowledgements`. |
| `acknowledged_at` | `TIMESTAMP` | `NOT NULL, DEFAULT CURRENT_TIMESTAMP` | NO | `CURRENT_TIMESTAMP` |  | No | — | `acknowledged_at` field stored on `schedule_conflict_acknowledgements`. |

- **Foreign Keys:** None
- **Indexes:** `idx_conflict_ack_student` (student_id; c); `sqlite_autoindex_schedule_conflict_acknowledgements_2` (student_id, conflict_key; UNIQUE u); `sqlite_autoindex_schedule_conflict_acknowledgements_1` (id; UNIQUE pk)

## schema_migrations

Tracks database schema migration versions applied to the database.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `version` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `schema_migrations`. |
| `applied_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `description` | `TEXT` | — | YES | — |  | No | — | `description` field stored on `schema_migrations`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_schema_migrations_1` (version; UNIQUE pk)

## schema_version

Stores `schema_version` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `version` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `schema_version`. |
| `version_num` | `INTEGER` | — | YES | — |  | No | — | `version_num` field stored on `schema_version`. |
| `applied_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `description` | `TEXT` | — | YES | — |  | No | — | `description` field stored on `schema_version`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_schema_version_1` (version; UNIQUE pk)

## season_rollover_audit_logs

Stores `season_rollover_audit_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `season_rollover_audit_logs`. |
| `rollover_id` | `TEXT` | — | YES | — |  | No | — | `rollover_id` field stored on `season_rollover_audit_logs`. |
| `admin_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `admin_id` field stored on `season_rollover_audit_logs`. |
| `action` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `season_label` | `TEXT` | — | YES | — |  | No | — | `season_label` field stored on `season_rollover_audit_logs`. |
| `cutoff_date` | `TEXT` | — | YES | — |  | No | — | `cutoff_date` field stored on `season_rollover_audit_logs`. |
| `graduated_batch_year` | `INTEGER` | — | YES | — |  | No | — | `graduated_batch_year` field stored on `season_rollover_audit_logs`. |
| `details` | `TEXT` | — | YES | — |  | No | — | `details` field stored on `season_rollover_audit_logs`. |
| `ip_address` | `TEXT` | — | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_rollover_audit_created` (created_at; c); `sqlite_autoindex_season_rollover_audit_logs_1` (id; UNIQUE pk)

## season_rollovers

Stores `season_rollovers` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `season_rollovers`. |
| `season_label` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `season_label` field stored on `season_rollovers`. |
| `cutoff_date` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `cutoff_date` field stored on `season_rollovers`. |
| `graduated_batch_year` | `INTEGER` | — | YES | — |  | No | — | `graduated_batch_year` field stored on `season_rollovers`. |
| `executed_by` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `executed_by` field stored on `season_rollovers`. |
| `executed_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `executed_at` field stored on `season_rollovers`. |
| `undo_expires_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `undo_expires_at` field stored on `season_rollovers`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'applied'` | NO | `'applied'` |  | No | — | `status` field stored on `season_rollovers`. |
| `counts_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `counts_json` field stored on `season_rollovers`. |
| `rollback_snapshot_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `rollback_snapshot_json` field stored on `season_rollovers`. |
| `export_payload_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `export_payload_json` field stored on `season_rollovers`. |
| `undone_by` | `TEXT` | — | YES | — |  | No | — | `undone_by` field stored on `season_rollovers`. |
| `undone_at` | `TEXT` | — | YES | — |  | No | — | `undone_at` field stored on `season_rollovers`. |

- **Foreign Keys:** None
- **Indexes:** `idx_season_rollovers_status` (status, executed_at; c); `sqlite_autoindex_season_rollovers_1` (id; UNIQUE pk)

## section_feedback

Stores `section_feedback` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `section_feedback`. |
| `section_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `section_name` field stored on `section_feedback`. |
| `rating` | `TEXT` | `NOT NULL, CHECK (rating IN ('up', 'down')` | NO | — |  | No | — | `rating` field stored on `section_feedback`. |
| `prompt_version` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `prompt_version` field stored on `section_feedback`. |
| `reason` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `reason` field stored on `section_feedback`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_section_feedback_section_ver` (section_name, prompt_version; c)

## secure_shared_reports

Stores `secure_shared_reports` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `secure_shared_reports`. |
| `token` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `analysis_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> analyses.id` | NO | — |  | No | — | References `analyses.id`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `is_active` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `is_active` field stored on `secure_shared_reports`. |
| `view_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `view_count` field stored on `secure_shared_reports`. |
| `expires_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `secure_shared_reports`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `revoked_at` | `TIMESTAMP` | — | YES | — |  | No | — | `revoked_at` field stored on `secure_shared_reports`. |
| `last_viewed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_viewed_at` field stored on `secure_shared_reports`. |

- **Foreign Keys:** `analysis_id` -> `analyses(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_secure_shared_reports_student` (student_id, created_at; c); `idx_secure_shared_reports_token` (token; c); `sqlite_autoindex_secure_shared_reports_2` (token; UNIQUE u); `sqlite_autoindex_secure_shared_reports_1` (id; UNIQUE pk)

## security_activity_log

Per-user account security audit log recording logins, password changes, 2FA updates, and anonymized IPs.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `security_activity_log`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `event_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `event_type` field stored on `security_activity_log`. |
| `description` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `description` field stored on `security_activity_log`. |
| `ip_masked` | `TEXT` | — | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `user_agent_safe` | `TEXT` | — | YES | — |  | No | — | `user_agent_safe` field stored on `security_activity_log`. |
| `status` | `TEXT` | `DEFAULT 'Success'` | YES | `'Success'` |  | No | — | `status` field stored on `security_activity_log`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_security_activity_log_1` (id; UNIQUE pk)

## security_settings

Stores `security_settings` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `setting_key` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `security_settings`. |
| `setting_value` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `setting_value` field stored on `security_settings`. |
| `updated_by` | `TEXT` | — | YES | — |  | No | — | `updated_by` field stored on `security_settings`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_security_settings_1` (setting_key; UNIQUE pk)

## shared_preparation_plans

Stores `shared_preparation_plans` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `shared_preparation_plans`. |
| `token` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `plan_title` | `TEXT` | `NOT NULL, DEFAULT 'Placement Preparation Plan'` | NO | `'Placement Preparation Plan'` |  | No | — | `plan_title` field stored on `shared_preparation_plans`. |
| `mentor_name` | `TEXT` | — | YES | — |  | No | — | `mentor_name` field stored on `shared_preparation_plans`. |
| `mentor_email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `selected_goal_ids_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `selected_goal_ids_json` field stored on `shared_preparation_plans`. |
| `is_active` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `is_active` field stored on `shared_preparation_plans`. |
| `view_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `view_count` field stored on `shared_preparation_plans`. |
| `expires_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `shared_preparation_plans`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `revoked_at` | `TIMESTAMP` | — | YES | — |  | No | — | `revoked_at` field stored on `shared_preparation_plans`. |
| `last_viewed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_viewed_at` field stored on `shared_preparation_plans`. |

- **Foreign Keys:** None
- **Indexes:** `idx_shared_prep_student` (student_id, is_active, created_at; c); `idx_shared_prep_token` (token; c); `sqlite_autoindex_shared_preparation_plans_2` (token; UNIQUE u); `sqlite_autoindex_shared_preparation_plans_1` (id; UNIQUE pk)

## shared_report_views

Stores `shared_report_views` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `shared_report_views`. |
| `share_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> shared_reports.id` | NO | — |  | No | — | References `shared_reports.id`. |
| `viewed_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `viewed_at` field stored on `shared_report_views`. |
| `viewer_ip` | `TEXT` | — | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `user_agent` | `TEXT` | — | YES | — |  | **Yes** (Device Metadata) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Client browser or device metadata. |

- **Foreign Keys:** `share_id` -> `shared_reports(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_shared_report_views_share` (share_id, viewed_at; c)

## shared_reports

Stores `shared_reports` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `shared_reports`. |
| `analysis_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> analyses.id` | NO | — |  | No | — | References `analyses.id`. |
| `student_id` | `TEXT` | `NOT NULL, DEFAULT 'default_student'` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `expires_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `shared_reports`. |
| `is_active` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `is_active` field stored on `shared_reports`. |
| `access_code` | `TEXT` | — | YES | — |  | No | — | `access_code` field stored on `shared_reports`. |

- **Foreign Keys:** `analysis_id` -> `analyses(id)` (ON UPDATE NO ACTION, ON DELETE CASCADE)
- **Indexes:** `idx_shared_reports_analysis` (analysis_id, is_active; c); `idx_shared_reports_student` (student_id, created_at; c); `sqlite_autoindex_shared_reports_1` (id; UNIQUE pk)

## skill_quiz_attempts

Stores `skill_quiz_attempts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `skill_quiz_attempts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `skill_key` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `skill_key` field stored on `skill_quiz_attempts`. |
| `skill_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `skill_name` field stored on `skill_quiz_attempts`. |
| `question_ids_json` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `question_ids_json` field stored on `skill_quiz_attempts`. |
| `score` | `INTEGER` | — | YES | — |  | No | — | `score` field stored on `skill_quiz_attempts`. |
| `total_questions` | `INTEGER` | `NOT NULL, DEFAULT 10` | NO | `10` |  | No | — | `total_questions` field stored on `skill_quiz_attempts`. |
| `pass_mark` | `INTEGER` | `NOT NULL, DEFAULT 7` | NO | `7` |  | No | — | `pass_mark` field stored on `skill_quiz_attempts`. |
| `passed` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `passed` field stored on `skill_quiz_attempts`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'started'` | NO | `'started'` |  | No | — | `status` field stored on `skill_quiz_attempts`. |
| `started_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `started_at` field stored on `skill_quiz_attempts`. |
| `completed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `completed_at` field stored on `skill_quiz_attempts`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_skill_quiz_attempts_1` (id; UNIQUE pk)

## skill_verifications

Stores `skill_verifications` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `skill_verifications`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, skill_key)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `skill_key` | `TEXT` | `NOT NULL, UNIQUE (student_id, skill_key)` | NO | — |  | No | — | `skill_key` field stored on `skill_verifications`. |
| `skill_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `skill_name` field stored on `skill_verifications`. |
| `quiz_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `quiz_id` field stored on `skill_verifications`. |
| `score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `score` field stored on `skill_verifications`. |
| `total_questions` | `INTEGER` | `NOT NULL, DEFAULT 10` | NO | `10` |  | No | — | `total_questions` field stored on `skill_verifications`. |
| `pass_mark` | `INTEGER` | `NOT NULL, DEFAULT 7` | NO | `7` |  | No | — | `pass_mark` field stored on `skill_verifications`. |
| `verified_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `verified_at` field stored on `skill_verifications`. |
| `expires_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `skill_verifications`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_skill_verifications_2` (student_id, skill_key; UNIQUE u); `sqlite_autoindex_skill_verifications_1` (id; UNIQUE pk)

## soft_deleted_items

Stores `soft_deleted_items` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `soft_deleted_items`. |
| `undo_token` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `entity_type` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `entity_type` field stored on `soft_deleted_items`. |
| `entity_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `entity_id` field stored on `soft_deleted_items`. |
| `entity_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `entity_title` field stored on `soft_deleted_items`. |
| `original_data` | `JSON` | `NOT NULL` | NO | — |  | No | — | `original_data` field stored on `soft_deleted_items`. |
| `deleted_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `deleted_at` field stored on `soft_deleted_items`. |
| `expires_at` | `DATETIME` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `soft_deleted_items`. |
| `restored` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `restored` field stored on `soft_deleted_items`. |

- **Foreign Keys:** None
- **Indexes:** `idx_sdi_student_active` (student_id, restored; c); `sqlite_autoindex_soft_deleted_items_1` (undo_token; UNIQUE u)

## star_stories

Stores `star_stories` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `star_stories`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `star_stories`. |
| `project_context` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `project_context` field stored on `star_stories`. |
| `competencies_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `competencies_json` field stored on `star_stories`. |
| `situation` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `task` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `action` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `result` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `total_words` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `total_words` field stored on `star_stories`. |
| `balance_score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `balance_score` field stored on `star_stories`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_star_stories_user` (user_id; c); `sqlite_autoindex_star_stories_1` (id; UNIQUE pk)

## student_achievement_badges

Stores `student_achievement_badges` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `student_achievement_badges`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, badge_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `badge_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, badge_id)` | NO | — |  | No | — | `badge_id` field stored on `student_achievement_badges`. |
| `earned_at` | `TIMESTAMP` | `NOT NULL, DEFAULT CURRENT_TIMESTAMP` | NO | `CURRENT_TIMESTAMP` |  | No | — | `earned_at` field stored on `student_achievement_badges`. |
| `is_public` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_public` field stored on `student_achievement_badges`. |
| `evidence_summary` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `evidence_summary` field stored on `student_achievement_badges`. |

- **Foreign Keys:** None
- **Indexes:** `idx_student_badges_sid` (student_id; c); `sqlite_autoindex_student_achievement_badges_2` (student_id, badge_id; UNIQUE u); `sqlite_autoindex_student_achievement_badges_1` (id; UNIQUE pk)

## student_action_card_dismissals

Stores `student_action_card_dismissals` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `dismissed_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `dismissed_at` field stored on `student_action_card_dismissals`. |
| `dismissed_until` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `dismissed_until` field stored on `student_action_card_dismissals`. |
| `action_id` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `action_id` field stored on `student_action_card_dismissals`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_student_action_card_dismissals_1` (student_id; UNIQUE pk)

## student_batch_profiles

Stores `student_batch_profiles` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `student_batch_profiles`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `graduation_year` | `INTEGER` | `NOT NULL, DEFAULT 2026` | NO | `2026` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `department` | `TEXT` | `NOT NULL, DEFAULT 'Computer Science'` | NO | `'Computer Science'` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `cgpa` | `REAL` | `DEFAULT 7.5` | YES | `7.5` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `placement_status` | `TEXT` | `DEFAULT 'seeking'` | YES | `'seeking'` |  | No | — | `placement_status` field stored on `student_batch_profiles`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_sbp_dept_year` (department, graduation_year; c); `sqlite_autoindex_student_batch_profiles_1` (user_id; UNIQUE u)

## student_behavioural_stories

Stores `student_behavioural_stories` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `student_behavioural_stories`. |
| `story_id` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | No | — | `story_id` field stored on `student_behavioural_stories`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `student_behavioural_stories`. |
| `situation` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `task` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `action` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `result` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `tags` | `TEXT` | `NOT NULL, DEFAULT '[]'` | NO | `'[]'` |  | No | — | `tags` field stored on `student_behavioural_stories`. |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_stories_student` (student_id; c); `sqlite_autoindex_student_behavioural_stories_1` (story_id; UNIQUE u)

## student_checklist_settings

Stores `student_checklist_settings` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `is_dismissed` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_dismissed` field stored on `student_checklist_settings`. |
| `dismissed_until` | `DATETIME` | — | YES | — |  | No | — | `dismissed_until` field stored on `student_checklist_settings`. |
| `completed_banner_seen` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `completed_banner_seen` field stored on `student_checklist_settings`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_student_checklist_settings_1` (student_id; UNIQUE pk)

## student_coding_submissions

Stores `student_coding_submissions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `student_coding_submissions`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `problem_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `problem_id` field stored on `student_coding_submissions`. |
| `problem_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `problem_title` field stored on `student_coding_submissions`. |
| `difficulty` | `TEXT` | `DEFAULT 'Medium'` | YES | `'Medium'` |  | No | — | `difficulty` field stored on `student_coding_submissions`. |
| `programming_language` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `programming_language` field stored on `student_coding_submissions`. |
| `solution_code` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `solution_code` field stored on `student_coding_submissions`. |
| `time_complexity` | `TEXT` | — | YES | — |  | No | — | `time_complexity` field stored on `student_coding_submissions`. |
| `space_complexity` | `TEXT` | — | YES | — |  | No | — | `space_complexity` field stored on `student_coding_submissions`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `is_passed` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `is_passed` field stored on `student_coding_submissions`. |
| `submitted_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `student_coding_submissions`. |

- **Foreign Keys:** None
- **Indexes:** `idx_scs_student_problem` (student_id, problem_id; c)

## student_courses

Student-tracked courses with platform, URL, target skill, progress percentage, status, and completion resume line suggestion.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `student_courses`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating personal course progress records. |
| `course_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `course_title` field stored on `student_courses`. |
| `platform` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `platform` field stored on `student_courses`. |
| `course_url` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `course_url` field stored on `student_courses`. |
| `target_skill` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `target_skill` field stored on `student_courses`. |
| `progress_pct` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `progress_pct` field stored on `student_courses`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'not_started'` | NO | `'not_started'` |  | No | — | `status` field stored on `student_courses`. |
| `resume_line` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `resume_line` field stored on `student_courses`. |
| `notes` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Career & Learning Data) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Optional personal study notes added by the student for a tracked course. |
| `completed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `completed_at` field stored on `student_courses`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_student_courses_skill` (student_id, target_skill; c); `idx_student_courses_student` (student_id, updated_at; c); `sqlite_autoindex_student_courses_1` (id; UNIQUE pk)

## student_deadline_preferences

Stores `student_deadline_preferences` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `alert_lead_days` | `INTEGER` | `NOT NULL, DEFAULT 3` | NO | `3` |  | No | — | `alert_lead_days` field stored on `student_deadline_preferences`. |
| `email_alerts_enabled` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `email_alerts_enabled` field stored on `student_deadline_preferences`. |
| `dashboard_alerts_enabled` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `dashboard_alerts_enabled` field stored on `student_deadline_preferences`. |
| `urgency_threshold_hours` | `INTEGER` | `NOT NULL, DEFAULT 24` | NO | `24` |  | No | — | `urgency_threshold_hours` field stored on `student_deadline_preferences`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_student_deadline_preferences_1` (student_id; UNIQUE pk)

## student_hr_answers

Stores `student_hr_answers` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `student_hr_answers`. |
| `answer_id` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | No | — | `answer_id` field stored on `student_hr_answers`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, question_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, question_id)` | NO | — |  | No | — | `question_id` field stored on `student_hr_answers`. |
| `question_text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_text` field stored on `student_hr_answers`. |
| `answer_text` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `word_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `word_count` field stored on `student_hr_answers`. |
| `speaking_time_seconds` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `speaking_time_seconds` field stored on `student_hr_answers`. |
| `ai_review_json` | `TEXT` | `DEFAULT NULL` | YES | `NULL` |  | No | — | `ai_review_json` field stored on `student_hr_answers`. |
| `created_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `DATETIME` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_hr_answers_student` (student_id; c); `idx_hr_answers_student_question` (student_id, question_id; c); `sqlite_autoindex_student_hr_answers_1` (answer_id; UNIQUE u); `sqlite_autoindex_student_hr_answers_2` (student_id, question_id; UNIQUE u)

## student_invitations

Stores `student_invitations` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `student_invitations`. |
| `email` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `name` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `branch` | `TEXT` | — | YES | — |  | No | — | `branch` field stored on `student_invitations`. |
| `graduation_year` | `INTEGER` | — | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `token` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'sent'` | NO | `'sent'` |  | No | — | `status` field stored on `student_invitations`. |
| `created_by` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `expires_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `expires_at` field stored on `student_invitations`. |
| `accepted_at` | `TIMESTAMP` | — | YES | — |  | No | — | `accepted_at` field stored on `student_invitations`. |
| `accepted_by` | `TEXT` | — | YES | — |  | No | — | `accepted_by` field stored on `student_invitations`. |
| `revoked_at` | `TIMESTAMP` | — | YES | — |  | No | — | `revoked_at` field stored on `student_invitations`. |
| `revoked_by` | `TEXT` | — | YES | — |  | No | — | `revoked_by` field stored on `student_invitations`. |
| `resend_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `resend_count` field stored on `student_invitations`. |
| `last_sent_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `last_sent_at` field stored on `student_invitations`. |

- **Foreign Keys:** None
- **Indexes:** `idx_invitations_created` (created_at; c); `idx_invitations_email` (email; c); `idx_invitations_status` (status; c); `idx_invitations_token` (token; c); `sqlite_autoindex_student_invitations_2` (token; UNIQUE u); `sqlite_autoindex_student_invitations_1` (id; UNIQUE pk)

## student_job_offers

Stores `student_job_offers` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `student_job_offers`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `student_job_offers`. |
| `role_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_title` field stored on `student_job_offers`. |
| `location` | `TEXT` | — | YES | — |  | No | — | `location` field stored on `student_job_offers`. |
| `work_mode` | `TEXT` | `DEFAULT 'Hybrid'` | YES | `'Hybrid'` |  | No | — | `work_mode` field stored on `student_job_offers`. |
| `base_salary` | `REAL` | `NOT NULL` | NO | — |  | **Yes** (Financial / Offer Compensation) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| `bonus` | `REAL` | `DEFAULT 0` | YES | `0` |  | **Yes** (Financial / Offer Compensation) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| `equity_annual` | `REAL` | `DEFAULT 0` | YES | `0` |  | **Yes** (Financial / Offer Compensation) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate compensation figure or salary expectation. |
| `benefits_summary` | `TEXT` | — | YES | — |  | No | — | `benefits_summary` field stored on `student_job_offers`. |
| `deadline_date` | `TEXT` | — | YES | — |  | No | — | `deadline_date` field stored on `student_job_offers`. |
| `status` | `TEXT` | `DEFAULT 'Pending Decision'` | YES | `'Pending Decision'` |  | No | — | `status` field stored on `student_job_offers`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_student_job_offers_1` (id; UNIQUE pk)

## student_learning_resource_progress

Stores `student_learning_resource_progress` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `student_learning_resource_progress`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, resource_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resource_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, resource_id)` | NO | — |  | No | — | `resource_id` field stored on `student_learning_resource_progress`. |
| `skill_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `skill_name` field stored on `student_learning_resource_progress`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'not_started'` | NO | `'not_started'` |  | No | — | `status` field stored on `student_learning_resource_progress`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_slrp_resource_id` (resource_id; c); `idx_slrp_user_id` (user_id; c); `sqlite_autoindex_student_learning_resource_progress_2` (user_id, resource_id; UNIQUE u); `sqlite_autoindex_student_learning_resource_progress_1` (id; UNIQUE pk)

## student_learning_resources

Stores `student_learning_resources` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `student_learning_resources`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, resource_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resource_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, resource_id)` | NO | — |  | No | — | `resource_id` field stored on `student_learning_resources`. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `student_learning_resources`. |
| `category` | `TEXT` | `NOT NULL, DEFAULT 'Core CS'` | NO | `'Core CS'` |  | No | — | `category` field stored on `student_learning_resources`. |
| `url` | `TEXT` | — | YES | — |  | No | — | `url` field stored on `student_learning_resources`. |
| `estimated_minutes` | `INTEGER` | `DEFAULT 30` | YES | `30` |  | No | — | `estimated_minutes` field stored on `student_learning_resources`. |
| `time_spent_minutes` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `time_spent_minutes` field stored on `student_learning_resources`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'not_started'` | NO | `'not_started'` |  | No | — | `status` field stored on `student_learning_resources`. |
| `notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `completed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `completed_at` field stored on `student_learning_resources`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_slr_user` (user_id, status; c); `sqlite_autoindex_student_learning_resources_1` (user_id, resource_id; UNIQUE u)

## student_notification_preferences

Stores `student_notification_preferences` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `student_notification_preferences`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, category)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `category` | `TEXT` | `NOT NULL, UNIQUE (user_id, category)` | NO | — |  | No | — | `category` field stored on `student_notification_preferences`. |
| `enabled` | `BOOLEAN` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `enabled` field stored on `student_notification_preferences`. |
| `email_enabled` | `BOOLEAN` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `email_enabled` field stored on `student_notification_preferences`. |
| `in_app_enabled` | `BOOLEAN` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `in_app_enabled` field stored on `student_notification_preferences`. |
| `frequency` | `TEXT` | `NOT NULL, DEFAULT 'realtime'` | NO | `'realtime'` |  | No | — | `frequency` field stored on `student_notification_preferences`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_notif_pref_user` (user_id; c); `sqlite_autoindex_student_notification_preferences_1` (user_id, category; UNIQUE u)

## student_outreach_drafts

Stores `student_outreach_drafts` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `student_outreach_drafts`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `template_key` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `template_key` field stored on `student_outreach_drafts`. |
| `target_company` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_role` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `recipient_name` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `personal_detail` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `personal_detail` field stored on `student_outreach_drafts`. |
| `subject` | `TEXT` | `NOT NULL, DEFAULT ''` | NO | `''` |  | No | — | `subject` field stored on `student_outreach_drafts`. |
| `message_body` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `message_body` field stored on `student_outreach_drafts`. |
| `max_chars` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `max_chars` field stored on `student_outreach_drafts`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_outreach_drafts_sid` (student_id, updated_at; c); `sqlite_autoindex_student_outreach_drafts_1` (id; UNIQUE pk)

## student_profiles

Candidate academic and career profile used for placement readiness, eligibility checks, and completion tracking.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Foreign key linking profile fields to the owning user account. |
| `full_name` | `TEXT` | — | YES | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's full name displayed on profile and exports. |
| `email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's profile contact email address. |
| `phone` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Optional student telephone number. |
| `department` | `TEXT` | — | YES | — |  | **Yes** (Academic Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's academic branch or department. |
| `grad_year` | `INTEGER` | — | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `cgpa` | `REAL` | — | YES | — |  | **Yes** (Academic Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Canonical 10-point CGPA score. |
| `backlogs` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_role` | `TEXT` | — | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_company` | `TEXT` | — | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `skills_json` | `TEXT` | — | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `linkedin_url` | `TEXT` | — | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's LinkedIn profile URL. |
| `github_url` | `TEXT` | — | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's GitHub profile URL. |
| `has_resume_uploaded` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `has_resume_uploaded` field stored on `student_profiles`. |
| `college` | `TEXT` | — | YES | — |  | **Yes** (Academic Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's college or university name. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `grade_value` | `REAL` | — | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `grade_scale` | `TEXT` | `DEFAULT 'cgpa_10'` | YES | `'cgpa_10'` |  | No | — | `grade_scale` field stored on `student_profiles`. |
| `cgpa_multiplier` | `REAL` | `DEFAULT 9.5` | YES | `9.5` |  | No | — | `cgpa_multiplier` field stored on `student_profiles`. |
| `is_alumni` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_alumni` field stored on `student_profiles`. |
| `alumni_since` | `TEXT` | — | YES | — |  | No | — | `alumni_since` field stored on `student_profiles`. |
| `rollover_id` | `TEXT` | — | YES | — |  | No | — | `rollover_id` field stored on `student_profiles`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_student_profiles_1` (student_id; UNIQUE pk)

## student_referral_codes

Stable personal classmate invite code assigned to each student.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Owning student account ID associated with the personal invite link. |
| `invite_code` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | No | — | `invite_code` field stored on `student_referral_codes`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_student_referral_codes_2` (invite_code; UNIQUE u); `sqlite_autoindex_student_referral_codes_1` (student_id; UNIQUE pk)

## student_referral_signups

Deduplicated count ledger recording new account registrations via a student's invite link without storing invitee personal details.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `student_referral_signups`. |
| `referrer_student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Referrer student ID whose invite link was used for a new signup. |
| `invitee_student_id` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Newly registered account ID used strictly for once-per-account deduplication (never displayed). |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_srs_referrer` (referrer_student_id, created_at; c); `sqlite_autoindex_student_referral_signups_2` (invitee_student_id; UNIQUE u); `sqlite_autoindex_student_referral_signups_1` (id; UNIQUE pk)

## student_resumes

Stored candidate resume versions and extracted text saved in the resume library.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `student_resumes`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `label` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `label` field stored on `student_resumes`. |
| `role_focus` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `role_focus` field stored on `student_resumes`. |
| `resume_filename` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `extracted_text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `extracted_text` field stored on `student_resumes`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_student_resumes_student_id` (student_id; c); `sqlite_autoindex_student_resumes_1` (id; UNIQUE pk)

## student_setup_checklists

Stores `student_setup_checklists` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `student_setup_checklists`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, task_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `task_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, task_id)` | NO | — |  | No | — | `task_id` field stored on `student_setup_checklists`. |
| `is_completed` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_completed` field stored on `student_setup_checklists`. |
| `completed_at` | `DATETIME` | — | YES | — |  | No | — | `completed_at` field stored on `student_setup_checklists`. |
| `is_dismissed` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_dismissed` field stored on `student_setup_checklists`. |
| `dismissed_at` | `DATETIME` | — | YES | — |  | No | — | `dismissed_at` field stored on `student_setup_checklists`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |

- **Foreign Keys:** None
- **Indexes:** `idx_ssc_student_task` (student_id, task_id; c); `sqlite_autoindex_student_setup_checklists_1` (student_id, task_id; UNIQUE u)

## student_streaks

Stores `student_streaks` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `current_streak` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `current_streak` field stored on `student_streaks`. |
| `longest_streak` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `longest_streak` field stored on `student_streaks`. |
| `last_activity_date` | `TEXT` | — | YES | — |  | No | — | `last_activity_date` field stored on `student_streaks`. |
| `total_active_days` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `total_active_days` field stored on `student_streaks`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_student_streaks_1` (student_id; UNIQUE pk)

## student_timezone_settings

Stores `student_timezone_settings` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `timezone_id` | `TEXT` | `NOT NULL, DEFAULT 'UTC'` | NO | `'UTC'` |  | No | — | `timezone_id` field stored on `student_timezone_settings`. |
| `auto_detect` | `BOOLEAN` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `auto_detect` field stored on `student_timezone_settings`. |
| `last_updated` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `last_updated` field stored on `student_timezone_settings`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_student_timezone_settings_1` (user_id; UNIQUE pk)

## student_weak_topic_statuses

Stores `student_weak_topic_statuses` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `student_weak_topic_statuses`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, topic_key)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic_key` | `TEXT` | `NOT NULL, UNIQUE (student_id, topic_key)` | NO | — |  | No | — | `topic_key` field stored on `student_weak_topic_statuses`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'active'` | NO | `'active'` |  | No | — | `status` field stored on `student_weak_topic_statuses`. |
| `notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_student_weak_topic_statuses` (student_id, topic_key; c); `sqlite_autoindex_student_weak_topic_statuses_2` (student_id, topic_key; UNIQUE u); `sqlite_autoindex_student_weak_topic_statuses_1` (id; UNIQUE pk)

## students

Stores `students` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `students`. |
| `roll_no` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | No | — | `roll_no` field stored on `students`. |
| `branch` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `branch` field stored on `students`. |
| `cgpa` | `REAL` | `NOT NULL` | NO | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `active_backlogs` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `status` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `status` field stored on `students`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_students_1` (roll_no; UNIQUE u)

## study_sessions

Stores `study_sessions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `study_sessions`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic` field stored on `study_sessions`. |
| `start_time` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `start_time` field stored on `study_sessions`. |
| `end_time` | `TIMESTAMP` | — | YES | — |  | No | — | `end_time` field stored on `study_sessions`. |
| `duration_seconds` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `duration_seconds` field stored on `study_sessions`. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'IN_PROGRESS'` | NO | `'IN_PROGRESS'` |  | No | — | `status` field stored on `study_sessions`. |
| `is_manual` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_manual` field stored on `study_sessions`. |
| `is_capped` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_capped` field stored on `study_sessions`. |
| `capped_reason` | `TEXT` | — | YES | — |  | No | — | `capped_reason` field stored on `study_sessions`. |
| `goal_id` | `INTEGER` | — | YES | — |  | No | — | `goal_id` field stored on `study_sessions`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_study_student_start` (student_id, start_time; c); `idx_study_student_status` (student_id, status; c); `idx_study_topic` (topic; c)

## subject_confidence_history

Stores `subject_confidence_history` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `subject_confidence_history`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `subject_key` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `subject_key` field stored on `subject_confidence_history`. |
| `confidence_score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `confidence_score` field stored on `subject_confidence_history`. |
| `recorded_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `recorded_at` field stored on `subject_confidence_history`. |

- **Foreign Keys:** None
- **Indexes:** None

## subject_confidence_ratings

Stores `subject_confidence_ratings` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `subject_confidence_ratings`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, subject_key)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `subject_key` | `TEXT` | `NOT NULL, UNIQUE (user_id, subject_key)` | NO | — |  | No | — | `subject_key` field stored on `subject_confidence_ratings`. |
| `subject_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `subject_name` field stored on `subject_confidence_ratings`. |
| `confidence_score` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `confidence_score` field stored on `subject_confidence_ratings`. |
| `notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_scr_user` (user_id; c); `sqlite_autoindex_subject_confidence_ratings_1` (user_id, subject_key; UNIQUE u)

## subject_interview_sessions

Stores `subject_interview_sessions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `session_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `subject_interview_sessions`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `subject_slug` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `subject_slug` field stored on `subject_interview_sessions`. |
| `subject_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `subject_name` field stored on `subject_interview_sessions`. |
| `question_text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_text` field stored on `subject_interview_sessions`. |
| `student_answer` | `TEXT` | — | YES | — |  | No | — | `student_answer` field stored on `subject_interview_sessions`. |
| `evaluation_json` | `TEXT` | — | YES | — |  | No | — | `evaluation_json` field stored on `subject_interview_sessions`. |
| `overall_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `overall_score` field stored on `subject_interview_sessions`. |
| `completed` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `completed` field stored on `subject_interview_sessions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_subj_sess_student` (student_id, subject_slug; c); `sqlite_autoindex_subject_interview_sessions_1` (session_id; UNIQUE pk)

## system_status_incidents

Stores `system_status_incidents` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `system_status_incidents`. |
| `title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `title` field stored on `system_status_incidents`. |
| `subsystem` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `subsystem` field stored on `system_status_incidents`. |
| `severity` | `TEXT` | `NOT NULL, DEFAULT 'maintenance'` | NO | `'maintenance'` |  | No | — | `severity` field stored on `system_status_incidents`. |
| `message` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `message` field stored on `system_status_incidents`. |
| `scheduled_start` | `TIMESTAMP` | — | YES | — |  | No | — | `scheduled_start` field stored on `system_status_incidents`. |
| `scheduled_end` | `TIMESTAMP` | — | YES | — |  | No | — | `scheduled_end` field stored on `system_status_incidents`. |
| `is_active` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `is_active` field stored on `system_status_incidents`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_ssi_active` (is_active; c)

## technical_self_assessments

Stores `technical_self_assessments` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `technical_self_assessments`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, skill_name)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `skill_name` | `TEXT` | `NOT NULL, UNIQUE (student_id, skill_name)` | NO | — |  | No | — | `skill_name` field stored on `technical_self_assessments`. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `technical_self_assessments`. |
| `proficiency_level` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `proficiency_level` field stored on `technical_self_assessments`. |
| `years_experience` | `REAL` | `DEFAULT 0` | YES | `0` |  | No | — | `years_experience` field stored on `technical_self_assessments`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_tech_assessments_student` (student_id, category; c); `sqlite_autoindex_technical_self_assessments_2` (student_id, skill_name; UNIQUE u); `sqlite_autoindex_technical_self_assessments_1` (id; UNIQUE pk)

## terms_acceptances

Audit log of Terms of Service versions and timestamps accepted by each user.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `terms_acceptances`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `terms_version` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `terms_version` field stored on `terms_acceptances`. |
| `accepted_at` | `TIMESTAMP` | `NOT NULL` | NO | — |  | No | — | `accepted_at` field stored on `terms_acceptances`. |
| `source` | `TEXT` | `NOT NULL, DEFAULT 'registration'` | NO | `'registration'` |  | No | — | `source` field stored on `terms_acceptances`. |

- **Foreign Keys:** None
- **Indexes:** `idx_terms_acceptances_user_version` (user_id, terms_version, accepted_at; c); `sqlite_autoindex_terms_acceptances_1` (id; UNIQUE pk)

## timed_gd_sessions

Stores `timed_gd_sessions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `timed_gd_sessions`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic` field stored on `timed_gd_sessions`. |
| `current_phase` | `TEXT` | `NOT NULL, DEFAULT 'preparation'` | NO | `'preparation'` |  | No | — | `current_phase` field stored on `timed_gd_sessions`. |
| `phase_duration_seconds` | `INTEGER` | `NOT NULL, DEFAULT 60` | NO | `60` |  | No | — | `phase_duration_seconds` field stored on `timed_gd_sessions`. |
| `phase_start_time` | `TIMESTAMP` | — | YES | — |  | No | — | `phase_start_time` field stored on `timed_gd_sessions`. |
| `preparation_notes` | `TEXT` | `DEFAULT ''` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `opening_statement` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `opening_statement` field stored on `timed_gd_sessions`. |
| `discussion_points` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `discussion_points` field stored on `timed_gd_sessions`. |
| `conclusion_statement` | `TEXT` | `DEFAULT ''` | YES | `''` |  | No | — | `conclusion_statement` field stored on `timed_gd_sessions`. |
| `total_time_spent_seconds` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `total_time_spent_seconds` field stored on `timed_gd_sessions`. |
| `overall_score` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `overall_score` field stored on `timed_gd_sessions`. |
| `evaluation_feedback` | `TEXT` | `DEFAULT '{}'` | YES | `'{}'` |  | No | — | `evaluation_feedback` field stored on `timed_gd_sessions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_tgd_user` (user_id; c)

## unsuitable_question_flags

Stores `unsuitable_question_flags` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `unsuitable_question_flags`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `session_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `session_id` field stored on `unsuitable_question_flags`. |
| `question_index` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `question_index` field stored on `unsuitable_question_flags`. |
| `question_hash` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_hash` field stored on `unsuitable_question_flags`. |
| `question_text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_text` field stored on `unsuitable_question_flags`. |
| `reason` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `reason` field stored on `unsuitable_question_flags`. |
| `comment` | `TEXT` | — | YES | — |  | No | — | `comment` field stored on `unsuitable_question_flags`. |
| `status` | `TEXT` | `DEFAULT 'Pending'` | YES | `'Pending'` |  | No | — | `status` field stored on `unsuitable_question_flags`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_unsuitable_question_flags_1` (id; UNIQUE pk)

## user_ai_quota_overrides

Stores `user_ai_quota_overrides` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `user_ai_quota_overrides`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, operation)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `operation` | `TEXT` | `NOT NULL, UNIQUE (user_id, operation)` | NO | — |  | No | — | `operation` field stored on `user_ai_quota_overrides`. |
| `custom_limit` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `custom_limit` field stored on `user_ai_quota_overrides`. |
| `created_by` | `TEXT` | — | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_quota_override_user` (user_id; c); `sqlite_autoindex_user_ai_quota_overrides_2` (user_id, operation; UNIQUE u); `sqlite_autoindex_user_ai_quota_overrides_1` (id; UNIQUE pk)

## user_calendar_feed_tokens

Stores `user_calendar_feed_tokens` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `user_calendar_feed_tokens`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `token_hash` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `feed_token` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `is_enabled` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `is_enabled` field stored on `user_calendar_feed_tokens`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `rotated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `rotated_at` field stored on `user_calendar_feed_tokens`. |
| `disabled_at` | `TIMESTAMP` | — | YES | — |  | No | — | `disabled_at` field stored on `user_calendar_feed_tokens`. |
| `last_accessed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_accessed_at` field stored on `user_calendar_feed_tokens`. |

- **Foreign Keys:** None
- **Indexes:** `idx_cal_feed_token_hash` (token_hash; c); `idx_cal_feed_user` (user_id; c); `sqlite_autoindex_user_calendar_feed_tokens_2` (user_id; UNIQUE u); `sqlite_autoindex_user_calendar_feed_tokens_3` (token_hash; UNIQUE u); `sqlite_autoindex_user_calendar_feed_tokens_1` (id; UNIQUE pk)

## user_company_watchlist

Stores `user_company_watchlist` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `user_company_watchlist`. |
| `student_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, company_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_id` | `TEXT` | `NOT NULL, UNIQUE (student_id, company_id)` | NO | — |  | No | — | `company_id` field stored on `user_company_watchlist`. |
| `company_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `company_name` field stored on `user_company_watchlist`. |
| `followed_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `followed_at` field stored on `user_company_watchlist`. |
| `last_viewed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `last_viewed_at` field stored on `user_company_watchlist`. |
| `notes` | `TEXT` | — | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |

- **Foreign Keys:** None
- **Indexes:** `idx_watchlist_company` (company_id; c); `idx_watchlist_company_name` (company_name; c); `idx_watchlist_student` (student_id, followed_at; c); `sqlite_autoindex_user_company_watchlist_1` (student_id, company_id; UNIQUE u)

## user_feedback

Stores `user_feedback` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `user_feedback`. |
| `student_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `rating` | `INTEGER` | `NOT NULL, CHECK (rating >= 1 AND rating <= 5)` | NO | — |  | No | — | `rating` field stored on `user_feedback`. |
| `category` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `category` field stored on `user_feedback`. |
| `comment` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `comment` field stored on `user_feedback`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_user_feedback_student` (student_id, created_at; c); `sqlite_autoindex_user_feedback_1` (id; UNIQUE pk)

## user_notification_states

Stores `user_notification_states` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `user_notification_states`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, notification_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `notification_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, notification_id)` | NO | — |  | No | — | `notification_id` field stored on `user_notification_states`. |
| `is_read` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_read` field stored on `user_notification_states`. |
| `is_dismissed` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_dismissed` field stored on `user_notification_states`. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_user_notification_states_2` (user_id, notification_id; UNIQUE u); `sqlite_autoindex_user_notification_states_1` (id; UNIQUE pk)

## user_push_preferences

Stores `user_push_preferences` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `push_enabled` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `push_enabled` field stored on `user_push_preferences`. |
| `quiet_hours_enabled` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `quiet_hours_enabled` field stored on `user_push_preferences`. |
| `quiet_start` | `TEXT` | `DEFAULT '22:00'` | YES | `'22:00'` |  | No | — | `quiet_start` field stored on `user_push_preferences`. |
| `quiet_end` | `TEXT` | `DEFAULT '07:00'` | YES | `'07:00'` |  | No | — | `quiet_end` field stored on `user_push_preferences`. |
| `timezone_offset_minutes` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `timezone_offset_minutes` field stored on `user_push_preferences`. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_user_push_preferences_1` (user_id; UNIQUE pk)

## users

Registered student and administrator accounts, authentication credentials, 2FA secrets, and Terms acceptance metadata.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Unique internal account identifier. |
| `name` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display name entered by the user at registration. |
| `email` | `TEXT` | `NOT NULL, UNIQUE, COLLATE NOCASE` | NO | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Verified college or personal email address used for login and alerts. |
| `password_hash` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Credentials) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Salted cryptographic password hash (never plaintext). |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `leaderboard_opt_in` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `leaderboard_opt_in` field stored on `users`. |
| `is_verified` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `is_verified` field stored on `users`. |
| `verification_token` | `TEXT` | — | YES | — |  | **Yes** (Auth / Verification Token) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `token_created_at` | `TIMESTAMP` | — | YES | — |  | No | — | `token_created_at` field stored on `users`. |
| `two_factor_enabled` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `two_factor_enabled` field stored on `users`. |
| `two_factor_secret` | `TEXT` | — | YES | — |  | **Yes** (Credentials) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Shared TOTP authenticator secret for 2FA verification. |
| `two_factor_backup_codes` | `TEXT` | — | YES | — |  | **Yes** (Credentials) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Hashed backup recovery codes JSON. |
| `terms_version_accepted` | `TEXT` | — | YES | — |  | No | — | `terms_version_accepted` field stored on `users`. |
| `terms_accepted_at` | `TIMESTAMP` | — | YES | — |  | No | — | `terms_accepted_at` field stored on `users`. |
| `is_active` | `INTEGER` | `NOT NULL, DEFAULT 1` | NO | `1` |  | No | — | `is_active` field stored on `users`. |
| `role` | `TEXT` | `NOT NULL, DEFAULT 'student'` | NO | `'student'` |  | No | — | `role` field stored on `users`. |
| `auth_provider` | `TEXT` | `NOT NULL, DEFAULT 'password'` | NO | `'password'` |  | No | — | `auth_provider` field stored on `users`. |
| `google_sub` | `TEXT` | `UNIQUE` | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Google OAuth subject identifier linked after verified email sign-in. |
| `account_status` | `TEXT` | `NOT NULL, DEFAULT 'active'` | NO | `'active'` |  | No | — | `account_status` field stored on `users`. |
| `is_read_only` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `is_read_only` field stored on `users`. |
| `graduated_batch_year` | `INTEGER` | — | YES | — |  | No | — | `graduated_batch_year` field stored on `users`. |
| `rollover_id` | `TEXT` | — | YES | — |  | No | — | `rollover_id` field stored on `users`. |

- **Foreign Keys:** None
- **Indexes:** `idx_users_created_at` (created_at; c); `idx_users_email` (email; c); `idx_users_google_sub` (google_sub; UNIQUE c); `sqlite_autoindex_users_2` (email; UNIQUE u); `sqlite_autoindex_users_1` (id; UNIQUE pk)

## vocabulary_submissions

Stores `vocabulary_submissions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `vocabulary_submissions`. |
| `kind` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `kind` field stored on `vocabulary_submissions`. |
| `raw_value` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `raw_value` field stored on `vocabulary_submissions`. |
| `submitted_by` | `TEXT` | — | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `status` | `TEXT` | `NOT NULL, DEFAULT 'pending'` | NO | `'pending'` |  | No | — | `status` field stored on `vocabulary_submissions`. |
| `mapped_canonical` | `TEXT` | — | YES | — |  | No | — | `mapped_canonical` field stored on `vocabulary_submissions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `reviewed_at` | `TIMESTAMP` | — | YES | — |  | No | — | `reviewed_at` field stored on `vocabulary_submissions`. |
| `reviewed_by` | `TEXT` | — | YES | — |  | No | — | `reviewed_by` field stored on `vocabulary_submissions`. |

- **Foreign Keys:** None
- **Indexes:** `idx_vocab_submissions_status_kind` (status, kind, created_at; c); `sqlite_autoindex_vocabulary_submissions_1` (id; UNIQUE pk)

## voice_interview_submissions

Recorded audio paths, transcripts, and speech analytics from voice interview practice.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `voice_interview_submissions`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Configurable Media/Draft Retention + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `session_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `session_id` field stored on `voice_interview_submissions`. |
| `question_id` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_id` field stored on `voice_interview_submissions`. |
| `question_text` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `question_text` field stored on `voice_interview_submissions`. |
| `duration_seconds` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | No | — | `duration_seconds` field stored on `voice_interview_submissions`. |
| `audio_format` | `TEXT` | `DEFAULT 'webm'` | YES | `'webm'` |  | No | — | `audio_format` field stored on `voice_interview_submissions`. |
| `raw_transcript` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Configurable Media/Draft Retention + Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `edited_transcript` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Resume & Career Content) | [Configurable Media/Draft Retention + Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `words_per_minute` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | No | — | `words_per_minute` field stored on `voice_interview_submissions`. |
| `filler_words_detected` | `TEXT` | `DEFAULT '[]'` | YES | `'[]'` |  | No | — | `filler_words_detected` field stored on `voice_interview_submissions`. |
| `confidence_score` | `REAL` | `DEFAULT 1.0` | YES | `1.0` |  | No | — | `confidence_score` field stored on `voice_interview_submissions`. |
| `status` | `TEXT` | `DEFAULT 'transcribed'` | YES | `'transcribed'` |  | No | — | `status` field stored on `voice_interview_submissions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_vis_user_sess` (user_id, session_id; c)

## web_push_dispatch_log

Stores `web_push_dispatch_log` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `web_push_dispatch_log`. |
| `user_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, reminder_id)` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `reminder_id` | `TEXT` | `NOT NULL, UNIQUE (user_id, reminder_id)` | NO | — |  | No | — | `reminder_id` field stored on `web_push_dispatch_log`. |
| `dispatched_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `dispatched_at` field stored on `web_push_dispatch_log`. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_web_push_dispatch_log_2` (user_id, reminder_id; UNIQUE u); `sqlite_autoindex_web_push_dispatch_log_1` (id; UNIQUE pk)

## web_push_subscriptions

Stores `web_push_subscriptions` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `web_push_subscriptions`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `endpoint` | `TEXT` | `NOT NULL, UNIQUE` | NO | — |  | No | — | `endpoint` field stored on `web_push_subscriptions`. |
| `p256dh` | `TEXT` | — | YES | — |  | No | — | `p256dh` field stored on `web_push_subscriptions`. |
| `auth` | `TEXT` | — | YES | — |  | No | — | `auth` field stored on `web_push_subscriptions`. |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_push_subs_user` (user_id; c); `sqlite_autoindex_web_push_subscriptions_2` (endpoint; UNIQUE u); `sqlite_autoindex_web_push_subscriptions_1` (id; UNIQUE pk)

## weekly_email_preferences

Stores `weekly_email_preferences` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `is_enabled` | `INTEGER` | `DEFAULT 1` | YES | `1` |  | No | — | `is_enabled` field stored on `weekly_email_preferences`. |
| `recipient_email` | `TEXT` | — | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_weekly_email_preferences_1` (user_id; UNIQUE pk)

## weekly_prep_goals

Stores `weekly_prep_goals` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `goals_json` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `goals_json` field stored on `weekly_prep_goals`. |
| `updated_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `sqlite_autoindex_weekly_prep_goals_1` (user_id; UNIQUE pk)

## weekly_study_blocks

Stores `weekly_study_blocks` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | `PRIMARY KEY, UNIQUE` | YES | — | YES | No | — | Primary key for `weekly_study_blocks`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `day_index` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `day_index` field stored on `weekly_study_blocks`. |
| `day_name` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `day_name` field stored on `weekly_study_blocks`. |
| `start_time` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `start_time` field stored on `weekly_study_blocks`. |
| `end_time` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `end_time` field stored on `weekly_study_blocks`. |
| `duration_minutes` | `INTEGER` | `NOT NULL` | NO | — |  | No | — | `duration_minutes` field stored on `weekly_study_blocks`. |
| `track_key` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `track_key` field stored on `weekly_study_blocks`. |
| `track_label` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `track_label` field stored on `weekly_study_blocks`. |
| `topic_title` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `topic_title` field stored on `weekly_study_blocks`. |
| `completed` | `INTEGER` | `NOT NULL, DEFAULT 0` | NO | `0` |  | No | — | `completed` field stored on `weekly_study_blocks`. |
| `created_at` | `TEXT` | `NOT NULL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

- **Foreign Keys:** None
- **Indexes:** `idx_weekly_study_user` (user_id, day_index, start_time; c); `sqlite_autoindex_weekly_study_blocks_1` (id; UNIQUE pk)

## weekly_summary_logs

Stores `weekly_summary_logs` records.

| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |
|---|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | YES | — | YES | No | — | Primary key for `weekly_summary_logs`. |
| `user_id` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `recipient_email` | `TEXT` | `NOT NULL` | NO | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `week_label` | `TEXT` | `NOT NULL` | NO | — |  | No | — | `week_label` field stored on `weekly_summary_logs`. |
| `problems_solved_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `problems_solved_count` field stored on `weekly_summary_logs`. |
| `interviews_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `interviews_count` field stored on `weekly_summary_logs`. |
| `avg_score` | `REAL` | `DEFAULT 0.0` | YES | `0.0` |  | No | — | `avg_score` field stored on `weekly_summary_logs`. |
| `upcoming_deadlines_count` | `INTEGER` | `DEFAULT 0` | YES | `0` |  | No | — | `upcoming_deadlines_count` field stored on `weekly_summary_logs`. |
| `sent_status` | `TEXT` | `DEFAULT 'sent'` | YES | `'sent'` |  | No | — | `sent_status` field stored on `weekly_summary_logs`. |
| `sent_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `sent_at` field stored on `weekly_summary_logs`. |

- **Foreign Keys:** None
- **Indexes:** `idx_wsl_user` (user_id, week_label; c)
