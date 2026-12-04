# Database Data Dictionary

> **Auto-generated from database migrations, service schemas, and [data/data_dictionary_annotations.json](../data/data_dictionary_annotations.json).**  
> Regenerate after any schema change with `python scripts/generate_data_dictionary.py` or verify freshness in CI via `python scripts/generate_data_dictionary.py --check`.

## Overview

- **Total Tables**: 157
- **Total Columns**: 1503
- **Personal Data Columns Marked (`PII`)**: 281 across 142 tables

## Personal Data Retention & Deletion Paths

Columns marked **Yes** under `Personal Data` are governed by the following retention and deletion workflows:

| Retention Key | Policy / Path | Enforcement & Code Reference |
|---|---|---|
| [`account_delete`](#personal-data-retention--deletion-paths) | **Account & Cascading Delete** | User-triggered via `/account/delete` (`db/users.py: delete_user_account_and_personal_data`) or automated inactivity purge via `INACTIVE_ACCOUNT_DAYS` (`utils/account_retention_service.py`). |
| [`analysis_delete`](#personal-data-retention--deletion-paths) | **Per-Analysis or Account Delete** | User-triggered deletion per report on `/history` (`DELETE /delete/<analysis_id>`) or cascading account erase via `/account/delete` (`db/users.py: delete_user_account_and_personal_data`). |
| [`catalog_reference`](#personal-data-retention--deletion-paths) | **Shared Non-Personal Reference Data** | Managed by administrators/maintainers; contains no student personal data. |
| [`ephemeral_token`](#personal-data-retention--deletion-paths) | **Short-Lived Token Expiry + Account Delete** | Expires automatically after verification/reset/session TTL and removed on `/account/delete` (`db/users.py`). |
| [`ip_anonymization`](#personal-data-retention--deletion-paths) | **Subnet Truncated + Account Delete** | IPv4 truncated to `/24` and IPv6 to `/48` by `ANONYMIZE_IPS` (`utils/security_activity_service.py`); purged with account deletion via `/account/delete`. |
| [`retention_policy`](#personal-data-retention--deletion-paths) | **Configurable Media/Draft Retention + Account Delete** | Controlled by `utils/data_retention_service.py` (30 days, 90 days, 1 year, or indefinite) and removed on `/account/delete`. |
| [`system_telemetry`](#personal-data-retention--deletion-paths) | **Operational Telemetry (No User PII)** | Stores aggregate or correlation metrics only; periodic log/metric pruning (`PERFORMANCE_RETENTION_DAYS`, `/admin/csp-violations/clear`). |

## Tables Index

- [`account_lockouts`](#account_lockouts)
- [`account_recovery_codes`](#account_recovery_codes) *(contains personal data)*
- [`admin_invitation_audit_logs`](#admin_invitation_audit_logs) *(contains personal data)*
- [`admin_user_audit_logs`](#admin_user_audit_logs) *(contains personal data)*
- [`ai_analysis_feedback_reports`](#ai_analysis_feedback_reports) *(contains personal data)*
- [`ai_call_metrics`](#ai_call_metrics)
- [`ai_quota_audit_logs`](#ai_quota_audit_logs) *(contains personal data)*
- [`analyses`](#analyses) *(contains personal data)*
- [`analysis_annotations`](#analysis_annotations) *(contains personal data)*
- [`analysis_cache`](#analysis_cache) *(contains personal data)*
- [`analysis_reproducibility_records`](#analysis_reproducibility_records) *(contains personal data)*
- [`analysis_section_feedback`](#analysis_section_feedback) *(contains personal data)*
- [`analysis_version_metadata`](#analysis_version_metadata) *(contains personal data)*
- [`announcement_audit_logs`](#announcement_audit_logs) *(contains personal data)*
- [`announcement_dismissals`](#announcement_dismissals) *(contains personal data)*
- [`announcements`](#announcements) *(contains personal data)*
- [`api_retry_records`](#api_retry_records) *(contains personal data)*
- [`application_deadline_reminders`](#application_deadline_reminders) *(contains personal data)*
- [`application_error_logs`](#application_error_logs) *(contains personal data)*
- [`application_offer_decision_notes`](#application_offer_decision_notes) *(contains personal data)*
- [`application_round_reflections`](#application_round_reflections) *(contains personal data)*
- [`application_rounds`](#application_rounds) *(contains personal data)*
- [`application_stage_history`](#application_stage_history) *(contains personal data)*
- [`aptitude_attempts`](#aptitude_attempts) *(contains personal data)*
- [`auth_sessions`](#auth_sessions) *(contains personal data)*
- [`batch_comparisons`](#batch_comparisons) *(contains personal data)*
- [`bookmarked_coding_questions`](#bookmarked_coding_questions) *(contains personal data)*
- [`bookmarked_interview_questions`](#bookmarked_interview_questions) *(contains personal data)*
- [`career_preferences`](#career_preferences) *(contains personal data)*
- [`changelog_user_state`](#changelog_user_state) *(contains personal data)*
- [`coding_bookmark_folders`](#coding_bookmark_folders) *(contains personal data)*
- [`coding_spaced_repetition`](#coding_spaced_repetition) *(contains personal data)*
- [`coding_submissions`](#coding_submissions) *(contains personal data)*
- [`cohort_benchmarks`](#cohort_benchmarks) *(contains personal data)*
- [`company_ppt_notes`](#company_ppt_notes) *(contains personal data)*
- [`company_preparation_checklists`](#company_preparation_checklists) *(contains personal data)*
- [`company_profile_suggestions`](#company_profile_suggestions) *(contains personal data)*
- [`company_profiles`](#company_profiles) *(contains personal data)*
- [`cs_flashcard_progress`](#cs_flashcard_progress) *(contains personal data)*
- [`csp_violation_summaries`](#csp_violation_summaries)
- [`custom_question_packs`](#custom_question_packs) *(contains personal data)*
- [`custom_topic_practice_sessions`](#custom_topic_practice_sessions) *(contains personal data)*
- [`daily_placement_prep_tasks`](#daily_placement_prep_tasks) *(contains personal data)*
- [`daily_prep_checkins`](#daily_prep_checkins) *(contains personal data)*
- [`daily_question_submissions`](#daily_question_submissions) *(contains personal data)*
- [`daily_user_ai_usage`](#daily_user_ai_usage) *(contains personal data)*
- [`demo_accounts`](#demo_accounts) *(contains personal data)*
- [`deprecated_api_metrics`](#deprecated_api_metrics) *(contains personal data)*
- [`drive_day_checklists`](#drive_day_checklists) *(contains personal data)*
- [`drive_logistics_plans`](#drive_logistics_plans) *(contains personal data)*
- [`dsa_topic_progress`](#dsa_topic_progress) *(contains personal data)*
- [`email_notification_preferences`](#email_notification_preferences) *(contains personal data)*
- [`email_verification_tokens`](#email_verification_tokens) *(contains personal data)*
- [`experience_moderation_logs`](#experience_moderation_logs) *(contains personal data)*
- [`explanation_feedback`](#explanation_feedback) *(contains personal data)*
- [`faculty_interventions`](#faculty_interventions) *(contains personal data)*
- [`failed_login_attempts`](#failed_login_attempts) *(contains personal data)*
- [`feature_flag_audit_logs`](#feature_flag_audit_logs) *(contains personal data)*
- [`feature_flags`](#feature_flags)
- [`feature_usage_daily`](#feature_usage_daily)
- [`feature_usage_settings`](#feature_usage_settings)
- [`gd_practice_attempts`](#gd_practice_attempts) *(contains personal data)*
- [`gd_practice_sessions`](#gd_practice_sessions)
- [`gemini_api_logs`](#gemini_api_logs)
- [`in_app_notifications`](#in_app_notifications) *(contains personal data)*
- [`inactive_account_warnings`](#inactive_account_warnings) *(contains personal data)*
- [`interview_experience_helpful_votes`](#interview_experience_helpful_votes) *(contains personal data)*
- [`interview_experiences`](#interview_experiences) *(contains personal data)*
- [`interview_flashcard_reviews`](#interview_flashcard_reviews) *(contains personal data)*
- [`interview_flashcards`](#interview_flashcards) *(contains personal data)*
- [`interview_preparation_notes`](#interview_preparation_notes) *(contains personal data)*
- [`interview_recovery_sessions`](#interview_recovery_sessions) *(contains personal data)*
- [`interview_session_state`](#interview_session_state) *(contains personal data)*
- [`interviews`](#interviews) *(contains personal data)*
- [`job_application_activity_timeline`](#job_application_activity_timeline) *(contains personal data)*
- [`job_application_contacts`](#job_application_contacts) *(contains personal data)*
- [`job_applications`](#job_applications) *(contains personal data)*
- [`mock_assessment_attempts`](#mock_assessment_attempts) *(contains personal data)*
- [`multi_role_comparisons`](#multi_role_comparisons) *(contains personal data)*
- [`notification_delivery_logs`](#notification_delivery_logs) *(contains personal data)*
- [`output_prediction_attempts`](#output_prediction_attempts) *(contains personal data)*
- [`password_reset_tokens`](#password_reset_tokens) *(contains personal data)*
- [`peer_accountability_groups`](#peer_accountability_groups) *(contains personal data)*
- [`peer_feedback_requests`](#peer_feedback_requests) *(contains personal data)*
- [`peer_feedback_submissions`](#peer_feedback_submissions) *(contains personal data)*
- [`peer_group_goals`](#peer_group_goals) *(contains personal data)*
- [`peer_group_member_progress`](#peer_group_member_progress) *(contains personal data)*
- [`peer_group_members`](#peer_group_members) *(contains personal data)*
- [`peer_mock_scorecards`](#peer_mock_scorecards) *(contains personal data)*
- [`pending_email_changes`](#pending_email_changes) *(contains personal data)*
- [`placement_applications`](#placement_applications) *(contains personal data)*
- [`placement_cell_batches`](#placement_cell_batches)
- [`placement_document_vault`](#placement_document_vault) *(contains personal data)*
- [`preparation_activity_log`](#preparation_activity_log) *(contains personal data)*
- [`preparation_calendar_events`](#preparation_calendar_events) *(contains personal data)*
- [`preparation_goals`](#preparation_goals) *(contains personal data)*
- [`preparation_snapshots`](#preparation_snapshots) *(contains personal data)*
- [`public_portfolio_reports`](#public_portfolio_reports)
- [`public_portfolios`](#public_portfolios) *(contains personal data)*
- [`reading_comfort_preferences`](#reading_comfort_preferences) *(contains personal data)*
- [`recently_viewed_jobs`](#recently_viewed_jobs) *(contains personal data)*
- [`recommendation_dismissals`](#recommendation_dismissals) *(contains personal data)*
- [`recruiter_contacts`](#recruiter_contacts) *(contains personal data)*
- [`referral_contacts`](#referral_contacts) *(contains personal data)*
- [`referral_outreach`](#referral_outreach) *(contains personal data)*
- [`request_performance_metrics`](#request_performance_metrics)
- [`resume_upload_fingerprints`](#resume_upload_fingerprints) *(contains personal data)*
- [`resume_version_custom_labels`](#resume_version_custom_labels) *(contains personal data)*
- [`resume_versions`](#resume_versions) *(contains personal data)*
- [`saved_internships`](#saved_internships) *(contains personal data)*
- [`saved_job_descriptions`](#saved_job_descriptions) *(contains personal data)*
- [`saved_question_explanations`](#saved_question_explanations) *(contains personal data)*
- [`schedule_conflict_acknowledgements`](#schedule_conflict_acknowledgements) *(contains personal data)*
- [`schema_migrations`](#schema_migrations)
- [`section_feedback`](#section_feedback)
- [`secure_shared_reports`](#secure_shared_reports) *(contains personal data)*
- [`security_activity_log`](#security_activity_log) *(contains personal data)*
- [`security_settings`](#security_settings)
- [`shared_preparation_plans`](#shared_preparation_plans) *(contains personal data)*
- [`shared_report_views`](#shared_report_views) *(contains personal data)*
- [`shared_reports`](#shared_reports) *(contains personal data)*
- [`skill_quiz_attempts`](#skill_quiz_attempts) *(contains personal data)*
- [`skill_verifications`](#skill_verifications) *(contains personal data)*
- [`soft_deleted_items`](#soft_deleted_items) *(contains personal data)*
- [`star_stories`](#star_stories) *(contains personal data)*
- [`student_achievement_badges`](#student_achievement_badges) *(contains personal data)*
- [`student_action_card_dismissals`](#student_action_card_dismissals) *(contains personal data)*
- [`student_batch_profiles`](#student_batch_profiles) *(contains personal data)*
- [`student_behavioural_stories`](#student_behavioural_stories) *(contains personal data)*
- [`student_checklist_settings`](#student_checklist_settings) *(contains personal data)*
- [`student_coding_submissions`](#student_coding_submissions) *(contains personal data)*
- [`student_deadline_preferences`](#student_deadline_preferences) *(contains personal data)*
- [`student_hr_answers`](#student_hr_answers) *(contains personal data)*
- [`student_invitations`](#student_invitations) *(contains personal data)*
- [`student_job_offers`](#student_job_offers) *(contains personal data)*
- [`student_learning_resource_progress`](#student_learning_resource_progress) *(contains personal data)*
- [`student_learning_resources`](#student_learning_resources) *(contains personal data)*
- [`student_notification_preferences`](#student_notification_preferences) *(contains personal data)*
- [`student_outreach_drafts`](#student_outreach_drafts) *(contains personal data)*
- [`student_profiles`](#student_profiles) *(contains personal data)*
- [`student_resumes`](#student_resumes) *(contains personal data)*
- [`student_setup_checklists`](#student_setup_checklists) *(contains personal data)*
- [`student_streaks`](#student_streaks) *(contains personal data)*
- [`student_timezone_settings`](#student_timezone_settings) *(contains personal data)*
- [`student_weak_topic_statuses`](#student_weak_topic_statuses) *(contains personal data)*
- [`study_sessions`](#study_sessions) *(contains personal data)*
- [`subject_confidence_history`](#subject_confidence_history) *(contains personal data)*
- [`subject_confidence_ratings`](#subject_confidence_ratings) *(contains personal data)*
- [`subject_interview_sessions`](#subject_interview_sessions) *(contains personal data)*
- [`system_status_incidents`](#system_status_incidents)
- [`technical_self_assessments`](#technical_self_assessments) *(contains personal data)*
- [`terms_acceptances`](#terms_acceptances) *(contains personal data)*
- [`unsuitable_question_flags`](#unsuitable_question_flags) *(contains personal data)*
- [`user_ai_quota_overrides`](#user_ai_quota_overrides) *(contains personal data)*
- [`user_company_watchlist`](#user_company_watchlist) *(contains personal data)*
- [`user_feedback`](#user_feedback) *(contains personal data)*
- [`user_notification_states`](#user_notification_states) *(contains personal data)*
- [`users`](#users) *(contains personal data)*
- [`vocabulary_submissions`](#vocabulary_submissions) *(contains personal data)*
- [`voice_interview_submissions`](#voice_interview_submissions) *(contains personal data)*
- [`weekly_email_preferences`](#weekly_email_preferences) *(contains personal data)*
- [`weekly_prep_goals`](#weekly_prep_goals) *(contains personal data)*
- [`weekly_summary_logs`](#weekly_summary_logs) *(contains personal data)*

## account_lockouts

Stores `account_lockouts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `identifier` | `TEXT` | YES | — | YES | No | — | Primary key for `account_lockouts`. |
| `locked_until` | `REAL` | NO | — |  | No | — | `locked_until` field stored on `account_lockouts`. |
| `created_at` | `REAL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `notified_at` | `REAL` | YES | — |  | No | — | `notified_at` field stored on `account_lockouts`. |

## account_recovery_codes

Hashed one-time 2FA recovery codes stored per user account.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `account_recovery_codes`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `code_hash` | `TEXT` | NO | — |  | **Yes** (Credentials) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Cryptographic credential or authentication secret. |
| `salt` | `TEXT` | NO | — |  | No | — | `salt` field stored on `account_recovery_codes`. |
| `is_consumed` | `INTEGER` | YES | `0` |  | No | — | `is_consumed` field stored on `account_recovery_codes`. |
| `consumed_at` | `DATETIME` | YES | — |  | No | — | `consumed_at` field stored on `account_recovery_codes`. |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `generation_batch_id` | `TEXT` | NO | — |  | No | — | `generation_batch_id` field stored on `account_recovery_codes`. |

## admin_invitation_audit_logs

Stores `admin_invitation_audit_logs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `admin_invitation_audit_logs`. |
| `admin_id` | `TEXT` | NO | — |  | No | — | `admin_id` field stored on `admin_invitation_audit_logs`. |
| `action` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `target_email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `invitation_id` | `TEXT` | YES | — |  | No | — | `invitation_id` field stored on `admin_invitation_audit_logs`. |
| `details` | `TEXT` | YES | — |  | No | — | `details` field stored on `admin_invitation_audit_logs`. |
| `ip_address` | `TEXT` | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## admin_user_audit_logs

Stores `admin_user_audit_logs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `admin_user_audit_logs`. |
| `admin_id` | `TEXT` | NO | — |  | No | — | `admin_id` field stored on `admin_user_audit_logs`. |
| `action` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `target_user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `target_email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `details` | `TEXT` | YES | — |  | No | — | `details` field stored on `admin_user_audit_logs`. |
| `ip_address` | `TEXT` | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## ai_analysis_feedback_reports

Stores `ai_analysis_feedback_reports` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `report_id` | `TEXT` | YES | — | YES | No | — | Primary key for `ai_analysis_feedback_reports`. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | References `analyses.id`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `category` | `TEXT` | NO | — |  | No | — | `category` field stored on `ai_analysis_feedback_reports`. |
| `field_affected` | `TEXT` | NO | `'general'` |  | No | — | `field_affected` field stored on `ai_analysis_feedback_reports`. |
| `claim_detail` | `TEXT` | NO | — |  | No | — | `claim_detail` field stored on `ai_analysis_feedback_reports`. |
| `proposed_correction` | `TEXT` | YES | — |  | No | — | `proposed_correction` field stored on `ai_analysis_feedback_reports`. |
| `status` | `TEXT` | NO | `'pending'` |  | No | — | `status` field stored on `ai_analysis_feedback_reports`. |
| `admin_notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `resolved_at` | `TIMESTAMP` | YES | — |  | No | — | `resolved_at` field stored on `ai_analysis_feedback_reports`. |

## ai_call_metrics

Privacy-safe operational telemetry for AI invocations (latency, tokens, error codes; zero prompts or content).

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `ai_call_metrics`. |
| `timestamp` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `feature` | `TEXT` | NO | `'analysis'` |  | No | — | `feature` field stored on `ai_call_metrics`. |
| `model` | `TEXT` | NO | — |  | No | — | `model` field stored on `ai_call_metrics`. |
| `latency_ms` | `REAL` | NO | `0.0` |  | No | — | `latency_ms` field stored on `ai_call_metrics`. |
| `token_count` | `INTEGER` | YES | `0` |  | No | — | `token_count` field stored on `ai_call_metrics`. |
| `prompt_tokens` | `INTEGER` | YES | `0` |  | No | — | `prompt_tokens` field stored on `ai_call_metrics`. |
| `candidate_tokens` | `INTEGER` | YES | `0` |  | No | — | `candidate_tokens` field stored on `ai_call_metrics`. |
| `success` | `INTEGER` | NO | `1` |  | No | — | `success` field stored on `ai_call_metrics`. |
| `error_type` | `TEXT` | YES | — |  | No | — | `error_type` field stored on `ai_call_metrics`. |

## ai_quota_audit_logs

Stores `ai_quota_audit_logs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `ai_quota_audit_logs`. |
| `admin_id` | `TEXT` | NO | — |  | No | — | `admin_id` field stored on `ai_quota_audit_logs`. |
| `action` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `target_user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `operation` | `TEXT` | NO | — |  | No | — | `operation` field stored on `ai_quota_audit_logs`. |
| `details` | `TEXT` | YES | — |  | No | — | `details` field stored on `ai_quota_audit_logs`. |
| `previous_value` | `TEXT` | YES | — |  | No | — | `previous_value` field stored on `ai_quota_audit_logs`. |
| `new_value` | `TEXT` | YES | — |  | No | — | `new_value` field stored on `ai_quota_audit_logs`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## analyses

Stored resume evaluation runs, ATS scores, extracted resume text, job descriptions, and AI guidance payloads.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `analyses`. |
| `resume_filename` | `TEXT` | NO | — |  | No | — | `resume_filename` field stored on `analyses`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `analyses`. |
| `job_description` | `TEXT` | YES | — |  | No | — | `job_description` field stored on `analyses`. |
| `results_json` | `TEXT` | NO | — |  | **Yes** (Resume & Career Data) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Structured evaluation JSON including extracted resume text (encrypted when key configured). |
| `student_id` | `TEXT` | YES | `'default_student'` |  | **Yes** (Account Identifier) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Owning student account ID isolating saved analyses. |
| `version_number` | `INTEGER` | YES | `1` |  | No | — | `version_number` field stored on `analyses`. |
| `target_role` | `TEXT` | YES | `'Software Engineer'` |  | **Yes** (Academic & Career Profile) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `stored_resume_id` | `TEXT` | YES | — |  | No | — | `stored_resume_id` field stored on `analyses`. |
| `stored_resume_label` | `TEXT` | YES | — |  | No | — | `stored_resume_label` field stored on `analyses`. |
| `is_demo` | `INTEGER` | NO | `0` |  | No | — | `is_demo` field stored on `analyses`. |

## analysis_annotations

Stores `analysis_annotations` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `analysis_annotations`. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | `analysis_id` field stored on `analysis_annotations`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `annotation_type` | `TEXT` | NO | `'note'` |  | No | — | `annotation_type` field stored on `analysis_annotations`. |
| `section` | `TEXT` | NO | `'General'` |  | No | — | `section` field stored on `analysis_annotations`. |
| `content` | `TEXT` | NO | — |  | No | — | `content` field stored on `analysis_annotations`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## analysis_cache

Stores `analysis_cache` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `input_hash` | `TEXT` | NO | — | YES | No | — | Primary key for `analysis_cache`. |
| `student_id` | `TEXT` | NO | `'default_student'` | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | References `analyses.id`. |
| `created_at` | `REAL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `expires_at` | `REAL` | NO | — |  | No | — | `expires_at` field stored on `analysis_cache`. |

## analysis_reproducibility_records

Stores `analysis_reproducibility_records` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `analysis_reproducibility_records`. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | `analysis_id` field stored on `analysis_reproducibility_records`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `input_fingerprint` | `TEXT` | NO | — |  | No | — | `input_fingerprint` field stored on `analysis_reproducibility_records`. |
| `config_fingerprint` | `TEXT` | NO | — |  | No | — | `config_fingerprint` field stored on `analysis_reproducibility_records`. |
| `model_identifier` | `TEXT` | NO | — |  | No | — | `model_identifier` field stored on `analysis_reproducibility_records`. |
| `temperature` | `REAL` | NO | — |  | No | — | `temperature` field stored on `analysis_reproducibility_records`. |
| `seed` | `INTEGER` | YES | — |  | No | — | `seed` field stored on `analysis_reproducibility_records`. |
| `summary_json` | `TEXT` | NO | — |  | No | — | `summary_json` field stored on `analysis_reproducibility_records`. |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## analysis_section_feedback

Stores `analysis_section_feedback` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `analysis_section_feedback`. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | `analysis_id` field stored on `analysis_section_feedback`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `section` | `TEXT` | NO | — |  | No | — | `section` field stored on `analysis_section_feedback`. |
| `rating` | `TEXT` | NO | — |  | No | — | `rating` field stored on `analysis_section_feedback`. |
| `comment` | `TEXT` | YES | — |  | No | — | `comment` field stored on `analysis_section_feedback`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## analysis_version_metadata

Stores `analysis_version_metadata` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `analysis_version_metadata`. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | `analysis_id` field stored on `analysis_version_metadata`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `model_name` | `TEXT` | NO | — |  | No | — | `model_name` field stored on `analysis_version_metadata`. |
| `model_version` | `TEXT` | NO | — |  | No | — | `model_version` field stored on `analysis_version_metadata`. |
| `prompt_version` | `TEXT` | NO | — |  | No | — | `prompt_version` field stored on `analysis_version_metadata`. |
| `prompt_fingerprint` | `TEXT` | NO | — |  | No | — | `prompt_fingerprint` field stored on `analysis_version_metadata`. |
| `execution_mode` | `TEXT` | NO | — |  | No | — | `execution_mode` field stored on `analysis_version_metadata`. |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## announcement_audit_logs

Stores `announcement_audit_logs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `announcement_audit_logs`. |
| `announcement_id` | `TEXT` | NO | — |  | No | — | `announcement_id` field stored on `announcement_audit_logs`. |
| `admin_id` | `TEXT` | NO | — |  | No | — | `admin_id` field stored on `announcement_audit_logs`. |
| `action` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `details` | `TEXT` | YES | — |  | No | — | `details` field stored on `announcement_audit_logs`. |
| `ip_address` | `TEXT` | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## announcement_dismissals

Stores `announcement_dismissals` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `announcement_dismissals`. |
| `announcement_id` | `TEXT` | NO | — |  | No | — | References `announcements.id`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `dismissed_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `dismissed_at` field stored on `announcement_dismissals`. |

## announcements

Stores `announcements` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `announcements`. |
| `text` | `TEXT` | NO | — |  | No | — | `text` field stored on `announcements`. |
| `severity` | `TEXT` | NO | `'info'` |  | No | — | `severity` field stored on `announcements`. |
| `start_time` | `TEXT` | NO | — |  | No | — | `start_time` field stored on `announcements`. |
| `end_time` | `TEXT` | NO | — |  | No | — | `end_time` field stored on `announcements`. |
| `link_url` | `TEXT` | YES | — |  | No | — | `link_url` field stored on `announcements`. |
| `link_label` | `TEXT` | YES | — |  | No | — | `link_label` field stored on `announcements`. |
| `is_active` | `INTEGER` | NO | `1` |  | No | — | `is_active` field stored on `announcements`. |
| `created_by` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## api_retry_records

Stores `api_retry_records` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `api_retry_records`. |
| `user_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `operation_type` | `TEXT` | NO | — |  | No | — | `operation_type` field stored on `api_retry_records`. |
| `endpoint` | `TEXT` | NO | — |  | No | — | `endpoint` field stored on `api_retry_records`. |
| `http_method` | `TEXT` | NO | `'POST'` |  | No | — | `http_method` field stored on `api_retry_records`. |
| `payload_json` | `TEXT` | NO | — |  | No | — | `payload_json` field stored on `api_retry_records`. |
| `idempotency_key` | `TEXT` | NO | — |  | No | — | `idempotency_key` field stored on `api_retry_records`. |
| `status` | `TEXT` | NO | `'failed'` |  | No | — | `status` field stored on `api_retry_records`. |
| `error_message` | `TEXT` | YES | — |  | No | — | `error_message` field stored on `api_retry_records`. |
| `retry_count` | `INTEGER` | NO | `0` |  | No | — | `retry_count` field stored on `api_retry_records`. |
| `max_retries` | `INTEGER` | NO | `3` |  | No | — | `max_retries` field stored on `api_retry_records`. |
| `last_response_json` | `TEXT` | YES | — |  | No | — | `last_response_json` field stored on `api_retry_records`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `expires_at` | `TIMESTAMP` | NO | — |  | No | — | `expires_at` field stored on `api_retry_records`. |

## application_deadline_reminders

Stores `application_deadline_reminders` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `application_deadline_reminders`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `source_type` | `TEXT` | NO | `'job_application'` |  | No | — | `source_type` field stored on `application_deadline_reminders`. |
| `source_id` | `TEXT` | NO | — |  | No | — | `source_id` field stored on `application_deadline_reminders`. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `application_deadline_reminders`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `application_deadline_reminders`. |
| `deadline_date` | `TEXT` | NO | — |  | No | — | `deadline_date` field stored on `application_deadline_reminders`. |
| `urgency_level` | `TEXT` | NO | `'upcoming'` |  | No | — | `urgency_level` field stored on `application_deadline_reminders`. |
| `is_acknowledged` | `INTEGER` | NO | `0` |  | No | — | `is_acknowledged` field stored on `application_deadline_reminders`. |
| `notification_dispatched_at` | `TIMESTAMP` | YES | — |  | No | — | `notification_dispatched_at` field stored on `application_deadline_reminders`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## application_error_logs

Stores `application_error_logs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `reference_id` | `TEXT` | YES | — | YES | No | — | Primary key for `application_error_logs`. |
| `error_type` | `TEXT` | NO | — |  | No | — | `error_type` field stored on `application_error_logs`. |
| `error_message` | `TEXT` | NO | — |  | No | — | `error_message` field stored on `application_error_logs`. |
| `sanitized_traceback` | `TEXT` | YES | — |  | No | — | `sanitized_traceback` field stored on `application_error_logs`. |
| `endpoint` | `TEXT` | YES | — |  | No | — | `endpoint` field stored on `application_error_logs`. |
| `http_method` | `TEXT` | YES | — |  | No | — | `http_method` field stored on `application_error_logs`. |
| `status_code` | `INTEGER` | NO | `500` |  | No | — | `status_code` field stored on `application_error_logs`. |
| `user_id` | `TEXT` | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `request_id` | `TEXT` | YES | — |  | No | — | `request_id` field stored on `application_error_logs`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## application_offer_decision_notes

Stores `application_offer_decision_notes` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `application_offer_decision_notes`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `application_id` | `INTEGER` | YES | — |  | No | — | `application_id` field stored on `application_offer_decision_notes`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `application_offer_decision_notes`. |
| `role_title` | `TEXT` | NO | — |  | No | — | `role_title` field stored on `application_offer_decision_notes`. |
| `ctc_lpa` | `REAL` | YES | `0.0` |  | No | — | `ctc_lpa` field stored on `application_offer_decision_notes`. |
| `work_location` | `TEXT` | YES | `'Hybrid / Remote'` |  | No | — | `work_location` field stored on `application_offer_decision_notes`. |
| `bond_terms` | `TEXT` | YES | `'None'` |  | No | — | `bond_terms` field stored on `application_offer_decision_notes`. |
| `bond_duration_months` | `INTEGER` | YES | `0` |  | No | — | `bond_duration_months` field stored on `application_offer_decision_notes`. |
| `probation_period_months` | `INTEGER` | YES | `3` |  | No | — | `probation_period_months` field stored on `application_offer_decision_notes`. |
| `travel_required_pct` | `INTEGER` | YES | `0` |  | No | — | `travel_required_pct` field stored on `application_offer_decision_notes`. |
| `growth_potential_rating` | `INTEGER` | YES | `3` |  | No | — | `growth_potential_rating` field stored on `application_offer_decision_notes`. |
| `work_life_balance_rating` | `INTEGER` | YES | `3` |  | No | — | `work_life_balance_rating` field stored on `application_offer_decision_notes`. |
| `culture_and_team_notes` | `TEXT` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `concerns_and_risks` | `TEXT` | YES | `''` |  | No | — | `concerns_and_risks` field stored on `application_offer_decision_notes`. |
| `hr_contact_info` | `TEXT` | YES | `''` |  | No | — | `hr_contact_info` field stored on `application_offer_decision_notes`. |
| `offer_deadline` | `TEXT` | YES | — |  | No | — | `offer_deadline` field stored on `application_offer_decision_notes`. |
| `joining_date` | `TEXT` | YES | — |  | No | — | `joining_date` field stored on `application_offer_decision_notes`. |
| `decision_status` | `TEXT` | YES | `'under_review'` |  | No | — | `decision_status` field stored on `application_offer_decision_notes`. |
| `decision_rationale` | `TEXT` | YES | `''` |  | No | — | `decision_rationale` field stored on `application_offer_decision_notes`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## application_round_reflections

Stores `application_round_reflections` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `application_round_reflections`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `application_id` | `TEXT` | NO | — |  | No | — | `application_id` field stored on `application_round_reflections`. |
| `round_id` | `TEXT` | NO | — |  | No | — | `round_id` field stored on `application_round_reflections`. |
| `round_name` | `TEXT` | NO | `''` |  | No | — | `round_name` field stored on `application_round_reflections`. |
| `company_name` | `TEXT` | NO | `''` |  | No | — | `company_name` field stored on `application_round_reflections`. |
| `role_title` | `TEXT` | NO | `''` |  | No | — | `role_title` field stored on `application_round_reflections`. |
| `went_well` | `TEXT` | NO | `''` |  | No | — | `went_well` field stored on `application_round_reflections`. |
| `what_was_hard` | `TEXT` | NO | `''` |  | No | — | `what_was_hard` field stored on `application_round_reflections`. |
| `topics_to_revise_json` | `TEXT` | NO | `'[]'` |  | No | — | `topics_to_revise_json` field stored on `application_round_reflections`. |
| `confidence_rating` | `INTEGER` | NO | `3` |  | No | — | `confidence_rating` field stored on `application_round_reflections`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## application_rounds

Stores `application_rounds` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `application_rounds`. |
| `application_id` | `TEXT` | NO | — |  | No | — | `application_id` field stored on `application_rounds`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `round_name` | `TEXT` | NO | — |  | No | — | `round_name` field stored on `application_rounds`. |
| `round_number` | `INTEGER` | NO | `1` |  | No | — | `round_number` field stored on `application_rounds`. |
| `status` | `TEXT` | NO | `'scheduled'` |  | No | — | `status` field stored on `application_rounds`. |
| `completed_at` | `TIMESTAMP` | YES | — |  | No | — | `completed_at` field stored on `application_rounds`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## application_stage_history

Stores `application_stage_history` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `application_stage_history`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `application_id` | `INTEGER` | NO | — |  | No | — | `application_id` field stored on `application_stage_history`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `application_stage_history`. |
| `job_title` | `TEXT` | NO | — |  | No | — | `job_title` field stored on `application_stage_history`. |
| `from_stage` | `TEXT` | YES | — |  | No | — | `from_stage` field stored on `application_stage_history`. |
| `to_stage` | `TEXT` | NO | — |  | No | — | `to_stage` field stored on `application_stage_history`. |
| `notes` | `TEXT` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `transitioned_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `transitioned_at` field stored on `application_stage_history`. |

## aptitude_attempts

Stores `aptitude_attempts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `aptitude_attempts`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `test_category` | `TEXT` | NO | — |  | No | — | `test_category` field stored on `aptitude_attempts`. |
| `total_questions` | `INTEGER` | NO | — |  | No | — | `total_questions` field stored on `aptitude_attempts`. |
| `correct_count` | `INTEGER` | NO | — |  | No | — | `correct_count` field stored on `aptitude_attempts`. |
| `score_percentage` | `REAL` | NO | — |  | No | — | `score_percentage` field stored on `aptitude_attempts`. |
| `time_taken_seconds` | `INTEGER` | NO | — |  | No | — | `time_taken_seconds` field stored on `aptitude_attempts`. |
| `time_limit_seconds` | `INTEGER` | NO | — |  | No | — | `time_limit_seconds` field stored on `aptitude_attempts`. |
| `timed_out` | `INTEGER` | NO | `0` |  | No | — | `timed_out` field stored on `aptitude_attempts`. |
| `topic_accuracy_json` | `TEXT` | NO | — |  | No | — | `topic_accuracy_json` field stored on `aptitude_attempts`. |
| `weak_topics_json` | `TEXT` | NO | — |  | No | — | `weak_topics_json` field stored on `aptitude_attempts`. |
| `results_json` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## auth_sessions

Server-side active login session registry with hashed opaque tokens, client labels, and revocation status.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `auth_sessions`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `token_hash` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `client_label` | `TEXT` | NO | `'Web browser'` |  | **Yes** (Device Metadata) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Client browser or device metadata. |
| `created_at` | `REAL` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `last_seen_at` | `REAL` | NO | — |  | No | — | `last_seen_at` field stored on `auth_sessions`. |
| `revoked_at` | `REAL` | YES | — |  | No | — | `revoked_at` field stored on `auth_sessions`. |

## batch_comparisons

Stores `batch_comparisons` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `batch_comparisons`. |
| `student_id` | `TEXT` | YES | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resume_filename` | `TEXT` | NO | — |  | No | — | `resume_filename` field stored on `batch_comparisons`. |
| `companies_json` | `TEXT` | NO | — |  | No | — | `companies_json` field stored on `batch_comparisons`. |
| `results_json` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## bookmarked_coding_questions

Stores `bookmarked_coding_questions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `bookmarked_coding_questions`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `problem_id` | `TEXT` | NO | — |  | No | — | `problem_id` field stored on `bookmarked_coding_questions`. |
| `problem_data` | `TEXT` | NO | — |  | No | — | `problem_data` field stored on `bookmarked_coding_questions`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `folder_id` | `TEXT` | YES | — |  | No | — | `folder_id` field stored on `bookmarked_coding_questions`. |

## bookmarked_interview_questions

Stores `bookmarked_interview_questions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `bookmarked_interview_questions`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_id` | `TEXT` | NO | — |  | No | — | `question_id` field stored on `bookmarked_interview_questions`. |
| `question_text` | `TEXT` | NO | — |  | No | — | `question_text` field stored on `bookmarked_interview_questions`. |
| `category` | `TEXT` | NO | `'Technical'` |  | No | — | `category` field stored on `bookmarked_interview_questions`. |
| `company_name` | `TEXT` | NO | `'General'` |  | No | — | `company_name` field stored on `bookmarked_interview_questions`. |
| `notes` | `TEXT` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `metadata_json` | `TEXT` | YES | `'{}'` |  | No | — | `metadata_json` field stored on `bookmarked_interview_questions`. |
| `is_practiced` | `INTEGER` | NO | `0` |  | No | — | `is_practiced` field stored on `bookmarked_interview_questions`. |
| `last_practiced_at` | `TIMESTAMP` | YES | — |  | No | — | `last_practiced_at` field stored on `bookmarked_interview_questions`. |
| `practice_answer` | `TEXT` | YES | `''` |  | No | — | `practice_answer` field stored on `bookmarked_interview_questions`. |
| `practice_evaluation_json` | `TEXT` | YES | `'{}'` |  | No | — | `practice_evaluation_json` field stored on `bookmarked_interview_questions`. |
| `last_score` | `REAL` | YES | — |  | No | — | `last_score` field stored on `bookmarked_interview_questions`. |
| `good_score_count` | `INTEGER` | NO | `0` |  | No | — | `good_score_count` field stored on `bookmarked_interview_questions`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## career_preferences

Stores `career_preferences` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `target_roles` | `TEXT` | YES | — |  | No | — | `target_roles` field stored on `career_preferences`. |
| `target_companies` | `TEXT` | YES | — |  | No | — | `target_companies` field stored on `career_preferences`. |
| `preferred_locations` | `TEXT` | YES | — |  | No | — | `preferred_locations` field stored on `career_preferences`. |
| `preferred_work_modes` | `TEXT` | YES | — |  | No | — | `preferred_work_modes` field stored on `career_preferences`. |
| `preferred_role_types` | `TEXT` | YES | — |  | No | — | `preferred_role_types` field stored on `career_preferences`. |
| `expected_salary_min` | `REAL` | YES | `0` |  | No | — | `expected_salary_min` field stored on `career_preferences`. |
| `preferred_industries` | `TEXT` | YES | — |  | No | — | `preferred_industries` field stored on `career_preferences`. |
| `primary_skills` | `TEXT` | YES | — |  | No | — | `primary_skills` field stored on `career_preferences`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## changelog_user_state

Stores `changelog_user_state` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `last_seen_entry_id` | `TEXT` | NO | — |  | No | — | `last_seen_entry_id` field stored on `changelog_user_state`. |
| `seen_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `seen_at` field stored on `changelog_user_state`. |

## coding_bookmark_folders

Stores `coding_bookmark_folders` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `coding_bookmark_folders`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `name` | `TEXT` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `description` | `TEXT` | YES | — |  | No | — | `description` field stored on `coding_bookmark_folders`. |
| `color_hex` | `TEXT` | NO | `'#3b82f6'` |  | No | — | `color_hex` field stored on `coding_bookmark_folders`. |
| `icon_name` | `TEXT` | NO | `'fa-folder'` |  | No | — | `icon_name` field stored on `coding_bookmark_folders`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## coding_spaced_repetition

Stores `coding_spaced_repetition` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `coding_spaced_repetition`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `problem_id` | `TEXT` | NO | — |  | No | — | `problem_id` field stored on `coding_spaced_repetition`. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `coding_spaced_repetition`. |
| `topic` | `TEXT` | YES | `'Data Structures'` |  | No | — | `topic` field stored on `coding_spaced_repetition`. |
| `difficulty` | `TEXT` | YES | `'Medium'` |  | No | — | `difficulty` field stored on `coding_spaced_repetition`. |
| `repetition_level` | `INTEGER` | YES | `0` |  | No | — | `repetition_level` field stored on `coding_spaced_repetition`. |
| `interval_days` | `INTEGER` | YES | `1` |  | No | — | `interval_days` field stored on `coding_spaced_repetition`. |
| `ease_factor` | `REAL` | YES | `2.5` |  | No | — | `ease_factor` field stored on `coding_spaced_repetition`. |
| `last_reviewed_at` | `TIMESTAMP` | YES | — |  | No | — | `last_reviewed_at` field stored on `coding_spaced_repetition`. |
| `next_review_at` | `TIMESTAMP` | NO | — |  | No | — | `next_review_at` field stored on `coding_spaced_repetition`. |
| `status` | `TEXT` | YES | `'active'` |  | No | — | `status` field stored on `coding_spaced_repetition`. |
| `review_count` | `INTEGER` | YES | `0` |  | No | — | `review_count` field stored on `coding_spaced_repetition`. |
| `history_log` | `TEXT` | YES | `'[]'` |  | No | — | `history_log` field stored on `coding_spaced_repetition`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## coding_submissions

Submitted code solutions, language, test pass counts, and evaluation feedback.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `coding_submissions`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | YES | — |  | No | — | `analysis_id` field stored on `coding_submissions`. |
| `question_title` | `TEXT` | NO | — |  | No | — | `question_title` field stored on `coding_submissions`. |
| `company_name` | `TEXT` | NO | `'General'` |  | No | — | `company_name` field stored on `coding_submissions`. |
| `language` | `TEXT` | NO | `'python'` |  | No | — | `language` field stored on `coding_submissions`. |
| `code` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `passed` | `INTEGER` | NO | `0` |  | No | — | `passed` field stored on `coding_submissions`. |
| `score` | `INTEGER` | NO | `0` |  | No | — | `score` field stored on `coding_submissions`. |
| `tests_passed` | `INTEGER` | NO | `0` |  | No | — | `tests_passed` field stored on `coding_submissions`. |
| `total_tests` | `INTEGER` | NO | `0` |  | No | — | `total_tests` field stored on `coding_submissions`. |
| `test_results_json` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `complexity_analysis` | `TEXT` | YES | — |  | No | — | `complexity_analysis` field stored on `coding_submissions`. |
| `feedback` | `TEXT` | YES | — |  | No | — | `feedback` field stored on `coding_submissions`. |
| `submitted_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `coding_submissions`. |

## cohort_benchmarks

Aggregated non-identifying cohort skill and readiness benchmarks.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `cohort_benchmarks`. |
| `analysis_id` | `TEXT` | YES | — |  | No | — | `analysis_id` field stored on `cohort_benchmarks`. |
| `student_handle` | `TEXT` | NO | — |  | No | — | `student_handle` field stored on `cohort_benchmarks`. |
| `department` | `TEXT` | NO | `'Computer Science'` |  | **Yes** (Academic & Career Profile) | [Shared Non-Personal Reference Data](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `grad_year` | `INTEGER` | NO | `2026` |  | **Yes** (Academic & Career Profile) | [Shared Non-Personal Reference Data](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `ats_score` | `INTEGER` | NO | `70` |  | No | — | `ats_score` field stored on `cohort_benchmarks`. |
| `job_match_score` | `INTEGER` | NO | `65` |  | No | — | `job_match_score` field stored on `cohort_benchmarks`. |
| `overall_score` | `REAL` | NO | `67.5` |  | No | — | `overall_score` field stored on `cohort_benchmarks`. |
| `target_company` | `TEXT` | NO | `'General'` |  | **Yes** (Academic & Career Profile) | [Shared Non-Personal Reference Data](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `skills_count` | `INTEGER` | NO | `0` |  | No | — | `skills_count` field stored on `cohort_benchmarks`. |
| `tier` | `TEXT` | NO | `'Silver'` |  | No | — | `tier` field stored on `cohort_benchmarks`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## company_ppt_notes

Stores `company_ppt_notes` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `company_ppt_notes`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `company_ppt_notes`. |
| `target_role` | `TEXT` | NO | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `session_date` | `TEXT` | NO | — |  | No | — | `session_date` field stored on `company_ppt_notes`. |
| `team_product_focus` | `TEXT` | NO | `''` |  | No | — | `team_product_focus` field stored on `company_ppt_notes`. |
| `compensation_bond_details` | `TEXT` | NO | `''` |  | No | — | `compensation_bond_details` field stored on `company_ppt_notes`. |
| `tech_stack_mentioned` | `TEXT` | NO | `''` |  | No | — | `tech_stack_mentioned` field stored on `company_ppt_notes`. |
| `smart_questions` | `TEXT` | NO | `''` |  | No | — | `smart_questions` field stored on `company_ppt_notes`. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## company_preparation_checklists

Stores `company_preparation_checklists` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `company_preparation_checklists`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `company_preparation_checklists`. |
| `checklist_json` | `TEXT` | NO | — |  | No | — | `checklist_json` field stored on `company_preparation_checklists`. |
| `completion_percentage` | `REAL` | NO | `0.0` |  | No | — | `completion_percentage` field stored on `company_preparation_checklists`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## company_profile_suggestions

Stores `company_profile_suggestions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `company_profile_suggestions`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `company_profile_suggestions`. |
| `suggestion_type` | `TEXT` | NO | `'new'` |  | No | — | `suggestion_type` field stored on `company_profile_suggestions`. |
| `target_company_id` | `TEXT` | YES | — |  | No | — | `target_company_id` field stored on `company_profile_suggestions`. |
| `existing_company_name` | `TEXT` | YES | — |  | No | — | `existing_company_name` field stored on `company_profile_suggestions`. |
| `industry` | `TEXT` | YES | — |  | No | — | `industry` field stored on `company_profile_suggestions`. |
| `website_url` | `TEXT` | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| `careers_url` | `TEXT` | YES | — |  | No | — | `careers_url` field stored on `company_profile_suggestions`. |
| `hiring_tier` | `TEXT` | YES | — |  | No | — | `hiring_tier` field stored on `company_profile_suggestions`. |
| `hiring_workflow_json` | `TEXT` | YES | `'[]'` |  | No | — | `hiring_workflow_json` field stored on `company_profile_suggestions`. |
| `primary_tech_stack_json` | `TEXT` | YES | `'[]'` |  | No | — | `primary_tech_stack_json` field stored on `company_profile_suggestions`. |
| `typical_ctc_range` | `TEXT` | YES | — |  | No | — | `typical_ctc_range` field stored on `company_profile_suggestions`. |
| `headquarters` | `TEXT` | YES | — |  | No | — | `headquarters` field stored on `company_profile_suggestions`. |
| `overview` | `TEXT` | YES | — |  | No | — | `overview` field stored on `company_profile_suggestions`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `submitter_name` | `TEXT` | YES | `'Anonymous Student'` |  | No | — | `submitter_name` field stored on `company_profile_suggestions`. |
| `submitter_email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `submitter_id` | `TEXT` | YES | `'default_student'` |  | No | — | `submitter_id` field stored on `company_profile_suggestions`. |
| `status` | `TEXT` | NO | `'pending'` |  | No | — | `status` field stored on `company_profile_suggestions`. |
| `moderator_notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `moderated_by` | `TEXT` | YES | — |  | No | — | `moderated_by` field stored on `company_profile_suggestions`. |
| `moderated_at` | `TIMESTAMP` | YES | — |  | No | — | `moderated_at` field stored on `company_profile_suggestions`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## company_profiles

Stores `company_profiles` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `company_profiles`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `company_profiles`. |
| `industry` | `TEXT` | NO | `'Technology'` |  | No | — | `industry` field stored on `company_profiles`. |
| `website_url` | `TEXT` | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| `careers_url` | `TEXT` | YES | — |  | No | — | `careers_url` field stored on `company_profiles`. |
| `logo_url` | `TEXT` | YES | — |  | No | — | `logo_url` field stored on `company_profiles`. |
| `overview` | `TEXT` | YES | — |  | No | — | `overview` field stored on `company_profiles`. |
| `hiring_tier` | `TEXT` | NO | `'Tier 1'` |  | No | — | `hiring_tier` field stored on `company_profiles`. |
| `hiring_workflow_json` | `TEXT` | YES | `'[]'` |  | No | — | `hiring_workflow_json` field stored on `company_profiles`. |
| `primary_tech_stack_json` | `TEXT` | YES | `'[]'` |  | No | — | `primary_tech_stack_json` field stored on `company_profiles`. |
| `typical_ctc_range` | `TEXT` | YES | — |  | No | — | `typical_ctc_range` field stored on `company_profiles`. |
| `headquarters` | `TEXT` | YES | — |  | No | — | `headquarters` field stored on `company_profiles`. |
| `is_active` | `INTEGER` | NO | `1` |  | No | — | `is_active` field stored on `company_profiles`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `source_name` | `TEXT` | YES | — |  | No | — | `source_name` field stored on `company_profiles`. |
| `source_url` | `TEXT` | YES | — |  | No | — | `source_url` field stored on `company_profiles`. |
| `last_updated` | `TEXT` | YES | — |  | No | — | `last_updated` field stored on `company_profiles`. |
| `drive_date` | `TEXT` | YES | — |  | No | — | `drive_date` field stored on `company_profiles`. |

## cs_flashcard_progress

Stores `cs_flashcard_progress` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | NO | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `card_id` | `TEXT` | NO | — | YES | No | — | Primary key for `cs_flashcard_progress`. |
| `status` | `TEXT` | NO | `'new'` |  | No | — | `status` field stored on `cs_flashcard_progress`. |
| `streak` | `INTEGER` | NO | `0` |  | No | — | `streak` field stored on `cs_flashcard_progress`. |
| `review_count` | `INTEGER` | NO | `0` |  | No | — | `review_count` field stored on `cs_flashcard_progress`. |
| `interval_days` | `INTEGER` | NO | `0` |  | No | — | `interval_days` field stored on `cs_flashcard_progress`. |
| `next_review_at` | `TEXT` | YES | — |  | No | — | `next_review_at` field stored on `cs_flashcard_progress`. |
| `last_reviewed_at` | `TEXT` | NO | — |  | No | — | `last_reviewed_at` field stored on `cs_flashcard_progress`. |

## csp_violation_summaries

De-duplicated `(directive, blocked_host, hit_count)` Content-Security-Policy violation counters (zero PII).

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `csp_violation_summaries`. |
| `directive` | `TEXT` | NO | — |  | No | — | `directive` field stored on `csp_violation_summaries`. |
| `blocked_host` | `TEXT` | NO | — |  | No | — | `blocked_host` field stored on `csp_violation_summaries`. |
| `hit_count` | `INTEGER` | NO | `1` |  | No | — | `hit_count` field stored on `csp_violation_summaries`. |
| `first_seen_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `first_seen_at` field stored on `csp_violation_summaries`. |
| `last_seen_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `last_seen_at` field stored on `csp_violation_summaries`. |

## custom_question_packs

Stores `custom_question_packs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `custom_question_packs`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `custom_question_packs`. |
| `description` | `TEXT` | YES | — |  | No | — | `description` field stored on `custom_question_packs`. |
| `category` | `TEXT` | YES | `'general'` |  | No | — | `category` field stored on `custom_question_packs`. |
| `difficulty` | `TEXT` | YES | `'intermediate'` |  | No | — | `difficulty` field stored on `custom_question_packs`. |
| `questions_json` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## custom_topic_practice_sessions

Stores `custom_topic_practice_sessions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `custom_topic_practice_sessions`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic_key` | `TEXT` | NO | — |  | No | — | `topic_key` field stored on `custom_topic_practice_sessions`. |
| `topic_title` | `TEXT` | NO | — |  | No | — | `topic_title` field stored on `custom_topic_practice_sessions`. |
| `difficulty` | `TEXT` | NO | — |  | No | — | `difficulty` field stored on `custom_topic_practice_sessions`. |
| `question_id` | `TEXT` | NO | — |  | No | — | `question_id` field stored on `custom_topic_practice_sessions`. |
| `question_text` | `TEXT` | NO | — |  | No | — | `question_text` field stored on `custom_topic_practice_sessions`. |
| `candidate_answer` | `TEXT` | YES | — |  | No | — | `candidate_answer` field stored on `custom_topic_practice_sessions`. |
| `evaluation_json` | `TEXT` | YES | — |  | No | — | `evaluation_json` field stored on `custom_topic_practice_sessions`. |
| `score` | `INTEGER` | YES | `0` |  | No | — | `score` field stored on `custom_topic_practice_sessions`. |
| `status` | `TEXT` | NO | `'in_progress'` |  | No | — | `status` field stored on `custom_topic_practice_sessions`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `completed_at` | `TIMESTAMP` | YES | — |  | No | — | `completed_at` field stored on `custom_topic_practice_sessions`. |

## daily_placement_prep_tasks

Stores `daily_placement_prep_tasks` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `daily_placement_prep_tasks`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `task_date` | `TEXT` | NO | — |  | No | — | `task_date` field stored on `daily_placement_prep_tasks`. |
| `task_type` | `TEXT` | NO | — |  | No | — | `task_type` field stored on `daily_placement_prep_tasks`. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `daily_placement_prep_tasks`. |
| `target_count` | `INTEGER` | YES | `1` |  | No | — | `target_count` field stored on `daily_placement_prep_tasks`. |
| `completed_count` | `INTEGER` | YES | `0` |  | No | — | `completed_count` field stored on `daily_placement_prep_tasks`. |
| `is_completed` | `INTEGER` | YES | `0` |  | No | — | `is_completed` field stored on `daily_placement_prep_tasks`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## daily_prep_checkins

Stores `daily_prep_checkins` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `daily_prep_checkins`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `checkin_date` | `TEXT` | NO | — |  | No | — | `checkin_date` field stored on `daily_prep_checkins`. |
| `category` | `TEXT` | NO | — |  | No | — | `category` field stored on `daily_prep_checkins`. |
| `minutes_spent` | `INTEGER` | NO | `30` |  | No | — | `minutes_spent` field stored on `daily_prep_checkins`. |
| `note` | `TEXT` | NO | `''` |  | No | — | `note` field stored on `daily_prep_checkins`. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## daily_question_submissions

Stores `daily_question_submissions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `daily_question_submissions`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_date` | `TEXT` | NO | — |  | No | — | `question_date` field stored on `daily_question_submissions`. |
| `question_id` | `TEXT` | NO | — |  | No | — | `question_id` field stored on `daily_question_submissions`. |
| `question_type` | `TEXT` | NO | — |  | No | — | `question_type` field stored on `daily_question_submissions`. |
| `student_answer` | `TEXT` | NO | — |  | No | — | `student_answer` field stored on `daily_question_submissions`. |
| `is_correct` | `INTEGER` | YES | `0` |  | No | — | `is_correct` field stored on `daily_question_submissions`. |
| `feedback` | `TEXT` | YES | — |  | No | — | `feedback` field stored on `daily_question_submissions`. |
| `submitted_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `daily_question_submissions`. |

## daily_user_ai_usage

Stores `daily_user_ai_usage` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `daily_user_ai_usage`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `operation` | `TEXT` | NO | — |  | No | — | `operation` field stored on `daily_user_ai_usage`. |
| `usage_date` | `TEXT` | NO | — |  | No | — | `usage_date` field stored on `daily_user_ai_usage`. |
| `used_count` | `INTEGER` | NO | `0` |  | No | — | `used_count` field stored on `daily_user_ai_usage`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## demo_accounts

Stores `demo_accounts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `demo_accounts`. |
| `full_name` | `TEXT` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `email` | `TEXT` | NO | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `university` | `TEXT` | YES | — |  | No | — | `university` field stored on `demo_accounts`. |
| `degree` | `TEXT` | YES | — |  | No | — | `degree` field stored on `demo_accounts`. |
| `graduation_year` | `INTEGER` | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `is_demo` | `INTEGER` | NO | `1` |  | No | — | `is_demo` field stored on `demo_accounts`. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## deprecated_api_metrics

Stores `deprecated_api_metrics` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `deprecated_api_metrics`. |
| `item_type` | `TEXT` | NO | — |  | No | — | `item_type` field stored on `deprecated_api_metrics`. |
| `item_name` | `TEXT` | NO | — |  | No | — | `item_name` field stored on `deprecated_api_metrics`. |
| `replacement` | `TEXT` | YES | — |  | No | — | `replacement` field stored on `deprecated_api_metrics`. |
| `endpoint` | `TEXT` | NO | — |  | No | — | `endpoint` field stored on `deprecated_api_metrics`. |
| `http_method` | `TEXT` | NO | `'GET'` |  | No | — | `http_method` field stored on `deprecated_api_metrics`. |
| `user_id` | `TEXT` | YES | `'anonymous'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `client_ip` | `TEXT` | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `user_agent` | `TEXT` | YES | — |  | **Yes** (Device Metadata) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Client browser or device metadata. |
| `timestamp` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## drive_day_checklists

Stores `drive_day_checklists` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `drive_day_checklists`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `application_id` | `TEXT` | YES | `''` |  | No | — | `application_id` field stored on `drive_day_checklists`. |
| `drive_mode` | `TEXT` | NO | `'offline'` |  | No | — | `drive_mode` field stored on `drive_day_checklists`. |
| `checklist_json` | `TEXT` | NO | — |  | No | — | `checklist_json` field stored on `drive_day_checklists`. |
| `total_items` | `INTEGER` | NO | `0` |  | No | — | `total_items` field stored on `drive_day_checklists`. |
| `completed_items` | `INTEGER` | NO | `0` |  | No | — | `completed_items` field stored on `drive_day_checklists`. |
| `completion_percentage` | `REAL` | NO | `0.0` |  | No | — | `completion_percentage` field stored on `drive_day_checklists`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## drive_logistics_plans

Stores `drive_logistics_plans` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `drive_logistics_plans`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `drive_logistics_plans`. |
| `venue_name` | `TEXT` | NO | — |  | No | — | `venue_name` field stored on `drive_logistics_plans`. |
| `venue_address` | `TEXT` | NO | `''` |  | No | — | `venue_address` field stored on `drive_logistics_plans`. |
| `drive_mode` | `TEXT` | NO | — |  | No | — | `drive_mode` field stored on `drive_logistics_plans`. |
| `dress_code` | `TEXT` | NO | — |  | No | — | `dress_code` field stored on `drive_logistics_plans`. |
| `drive_date` | `TEXT` | NO | — |  | No | — | `drive_date` field stored on `drive_logistics_plans`. |
| `reporting_time` | `TEXT` | NO | — |  | No | — | `reporting_time` field stored on `drive_logistics_plans`. |
| `commute_minutes` | `INTEGER` | NO | — |  | No | — | `commute_minutes` field stored on `drive_logistics_plans`. |
| `buffer_minutes` | `INTEGER` | NO | — |  | No | — | `buffer_minutes` field stored on `drive_logistics_plans`. |
| `morning_prep_minutes` | `INTEGER` | NO | — |  | No | — | `morning_prep_minutes` field stored on `drive_logistics_plans`. |
| `transport_mode` | `TEXT` | NO | `''` |  | No | — | `transport_mode` field stored on `drive_logistics_plans`. |
| `checklist_json` | `TEXT` | NO | — |  | No | — | `checklist_json` field stored on `drive_logistics_plans`. |
| `notes` | `TEXT` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## dsa_topic_progress

Stores `dsa_topic_progress` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | NO | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic_id` | `TEXT` | NO | — | YES | No | — | Primary key for `dsa_topic_progress`. |
| `easy_solved` | `INTEGER` | NO | `0` |  | No | — | `easy_solved` field stored on `dsa_topic_progress`. |
| `medium_solved` | `INTEGER` | NO | `0` |  | No | — | `medium_solved` field stored on `dsa_topic_progress`. |
| `hard_solved` | `INTEGER` | NO | `0` |  | No | — | `hard_solved` field stored on `dsa_topic_progress`. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## email_notification_preferences

Per-student email address, opt-in flags, and preferred output locale for notifications.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `output_language` | `TEXT` | NO | `'en'` |  | No | — | `output_language` field stored on `email_notification_preferences`. |
| `email_enabled` | `INTEGER` | NO | `1` |  | No | — | `email_enabled` field stored on `email_notification_preferences`. |
| `notify_welcome` | `INTEGER` | NO | `1` |  | No | — | `notify_welcome` field stored on `email_notification_preferences`. |
| `notify_application_created` | `INTEGER` | NO | `1` |  | No | — | `notify_application_created` field stored on `email_notification_preferences`. |
| `notify_status_change` | `INTEGER` | NO | `1` |  | No | — | `notify_status_change` field stored on `email_notification_preferences`. |
| `notify_interview_reminder` | `INTEGER` | NO | `1` |  | No | — | `notify_interview_reminder` field stored on `email_notification_preferences`. |
| `notify_deadline_reminder` | `INTEGER` | NO | `1` |  | No | — | `notify_deadline_reminder` field stored on `email_notification_preferences`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## email_verification_tokens

Single-use email verification tokens issued during registration.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `email_verification_tokens`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `token_hash` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `expires_at` | `INTEGER` | NO | — |  | No | — | `expires_at` field stored on `email_verification_tokens`. |
| `used_at` | `INTEGER` | YES | `NULL` |  | No | — | `used_at` field stored on `email_verification_tokens`. |
| `created_at` | `INTEGER` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## experience_moderation_logs

Stores `experience_moderation_logs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `experience_moderation_logs`. |
| `experience_id` | `TEXT` | NO | — |  | No | — | `experience_id` field stored on `experience_moderation_logs`. |
| `action` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `previous_status` | `TEXT` | YES | — |  | No | — | `previous_status` field stored on `experience_moderation_logs`. |
| `new_status` | `TEXT` | NO | — |  | No | — | `new_status` field stored on `experience_moderation_logs`. |
| `moderator_id` | `TEXT` | NO | — |  | No | — | `moderator_id` field stored on `experience_moderation_logs`. |
| `reason` | `TEXT` | YES | — |  | No | — | `reason` field stored on `experience_moderation_logs`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## explanation_feedback

Stores `explanation_feedback` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | NO | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `explanation_id` | `TEXT` | NO | — | YES | No | — | Primary key for `explanation_feedback`. |
| `feedback_type` | `TEXT` | NO | — |  | No | — | `feedback_type` field stored on `explanation_feedback`. |
| `comment` | `TEXT` | YES | — |  | No | — | `comment` field stored on `explanation_feedback`. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## faculty_interventions

Stores `faculty_interventions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `faculty_interventions`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `student_name` | `TEXT` | YES | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `student_email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `department` | `TEXT` | NO | `'Computer Science'` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `graduation_year` | `INTEGER` | NO | `2026` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `category` | `TEXT` | NO | — |  | No | — | `category` field stored on `faculty_interventions`. |
| `urgency_level` | `TEXT` | NO | `'medium'` |  | No | — | `urgency_level` field stored on `faculty_interventions`. |
| `explanation` | `TEXT` | NO | — |  | No | — | `explanation` field stored on `faculty_interventions`. |
| `explanation_detail` | `TEXT` | YES | — |  | No | — | `explanation_detail` field stored on `faculty_interventions`. |
| `suggested_action` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `status` | `TEXT` | NO | `'pending'` |  | No | — | `status` field stored on `faculty_interventions`. |
| `snoozed_until` | `TEXT` | YES | — |  | No | — | `snoozed_until` field stored on `faculty_interventions`. |
| `action_notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `resolved_by` | `TEXT` | YES | — |  | No | — | `resolved_by` field stored on `faculty_interventions`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## failed_login_attempts

Stores `failed_login_attempts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `failed_login_attempts`. |
| `identifier` | `TEXT` | NO | — |  | No | — | `identifier` field stored on `failed_login_attempts`. |
| `ip_address` | `TEXT` | NO | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `attempted_at` | `REAL` | NO | — |  | No | — | `attempted_at` field stored on `failed_login_attempts`. |

## feature_flag_audit_logs

Stores `feature_flag_audit_logs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `feature_flag_audit_logs`. |
| `flag_key` | `TEXT` | NO | — |  | No | — | `flag_key` field stored on `feature_flag_audit_logs`. |
| `admin_id` | `TEXT` | NO | — |  | No | — | `admin_id` field stored on `feature_flag_audit_logs`. |
| `action` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `previous_state` | `TEXT` | YES | — |  | No | — | `previous_state` field stored on `feature_flag_audit_logs`. |
| `new_state` | `TEXT` | YES | — |  | No | — | `new_state` field stored on `feature_flag_audit_logs`. |
| `details` | `TEXT` | YES | — |  | No | — | `details` field stored on `feature_flag_audit_logs`. |
| `ip_address` | `TEXT` | YES | — |  | **Yes** (Network / IP) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Client network address (anonymized via ANONYMIZE_IPS where applicable). |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## feature_flags

Administrative feature toggle and percentage rollout configuration.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `key` | `TEXT` | YES | — | YES | No | — | Primary key for `feature_flags`. |
| `description` | `TEXT` | YES | — |  | No | — | `description` field stored on `feature_flags`. |
| `is_enabled` | `INTEGER` | NO | `0` |  | No | — | `is_enabled` field stored on `feature_flags`. |
| `rollout_percentage` | `INTEGER` | NO | `100` |  | No | — | `rollout_percentage` field stored on `feature_flags`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## feature_usage_daily

Stores `feature_usage_daily` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `usage_date` | `TEXT` | NO | — | YES | No | — | Primary key for `feature_usage_daily`. |
| `feature_key` | `TEXT` | NO | — | YES | No | — | Primary key for `feature_usage_daily`. |
| `count` | `INTEGER` | NO | `0` |  | No | — | `count` field stored on `feature_usage_daily`. |

## feature_usage_settings

Stores `feature_usage_settings` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `setting_key` | `TEXT` | YES | — | YES | No | — | Primary key for `feature_usage_settings`. |
| `setting_value` | `TEXT` | NO | — |  | No | — | `setting_value` field stored on `feature_usage_settings`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## gd_practice_attempts

Group discussion practice essays and AI evaluation feedback scores.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `gd_practice_attempts`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic_id` | `TEXT` | YES | — |  | No | — | `topic_id` field stored on `gd_practice_attempts`. |
| `topic_title` | `TEXT` | NO | — |  | No | — | `topic_title` field stored on `gd_practice_attempts`. |
| `category` | `TEXT` | NO | — |  | No | — | `category` field stored on `gd_practice_attempts`. |
| `contribution_type` | `TEXT` | NO | — |  | No | — | `contribution_type` field stored on `gd_practice_attempts`. |
| `contribution_text` | `TEXT` | NO | — |  | No | — | `contribution_text` field stored on `gd_practice_attempts`. |
| `word_count` | `INTEGER` | YES | `0` |  | No | — | `word_count` field stored on `gd_practice_attempts`. |
| `overall_score` | `INTEGER` | YES | `0` |  | No | — | `overall_score` field stored on `gd_practice_attempts`. |
| `content_score` | `INTEGER` | YES | `0` |  | No | — | `content_score` field stored on `gd_practice_attempts`. |
| `structure_score` | `INTEGER` | YES | `0` |  | No | — | `structure_score` field stored on `gd_practice_attempts`. |
| `balance_score` | `INTEGER` | YES | `0` |  | No | — | `balance_score` field stored on `gd_practice_attempts`. |
| `clarity_score` | `INTEGER` | YES | `0` |  | No | — | `clarity_score` field stored on `gd_practice_attempts`. |
| `stronger_opening` | `TEXT` | YES | — |  | No | — | `stronger_opening` field stored on `gd_practice_attempts`. |
| `missed_counterpoint` | `TEXT` | YES | — |  | No | — | `missed_counterpoint` field stored on `gd_practice_attempts`. |
| `feedback_json` | `TEXT` | YES | — |  | No | — | `feedback_json` field stored on `gd_practice_attempts`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## gd_practice_sessions

Stores `gd_practice_sessions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `gd_practice_sessions`. |
| `category` | `TEXT` | NO | — |  | No | — | `category` field stored on `gd_practice_sessions`. |
| `topic` | `TEXT` | NO | — |  | No | — | `topic` field stored on `gd_practice_sessions`. |
| `overall_score` | `INTEGER` | NO | — |  | No | — | `overall_score` field stored on `gd_practice_sessions`. |
| `result_json` | `TEXT` | NO | — |  | No | — | `result_json` field stored on `gd_practice_sessions`. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## gemini_api_logs

Aggregated Gemini API token and estimated cost logs without candidate prompt content.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `gemini_api_logs`. |
| `endpoint` | `TEXT` | NO | — |  | No | — | `endpoint` field stored on `gemini_api_logs`. |
| `model_name` | `TEXT` | NO | — |  | No | — | `model_name` field stored on `gemini_api_logs`. |
| `prompt_tokens` | `INTEGER` | YES | `0` |  | No | — | `prompt_tokens` field stored on `gemini_api_logs`. |
| `candidate_tokens` | `INTEGER` | YES | `0` |  | No | — | `candidate_tokens` field stored on `gemini_api_logs`. |
| `total_tokens` | `INTEGER` | YES | `0` |  | No | — | `total_tokens` field stored on `gemini_api_logs`. |
| `estimated_cost_usd` | `REAL` | YES | `0.0` |  | No | — | `estimated_cost_usd` field stored on `gemini_api_logs`. |
| `latency_ms` | `INTEGER` | YES | `0` |  | No | — | `latency_ms` field stored on `gemini_api_logs`. |
| `status` | `TEXT` | NO | `'success'` |  | No | — | `status` field stored on `gemini_api_logs`. |
| `error_message` | `TEXT` | YES | — |  | No | — | `error_message` field stored on `gemini_api_logs`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## in_app_notifications

Stores `in_app_notifications` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `in_app_notifications`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `in_app_notifications`. |
| `message` | `TEXT` | NO | — |  | No | — | `message` field stored on `in_app_notifications`. |
| `category` | `TEXT` | YES | `'system_alert'` |  | No | — | `category` field stored on `in_app_notifications`. |
| `priority` | `TEXT` | YES | `'normal'` |  | No | — | `priority` field stored on `in_app_notifications`. |
| `action_url` | `TEXT` | YES | — |  | No | — | `action_url` field stored on `in_app_notifications`. |
| `is_read` | `INTEGER` | YES | `0` |  | No | — | `is_read` field stored on `in_app_notifications`. |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## inactive_account_warnings

Tracks 30-day and 7-day inactivity warning notices sent prior to automated account deletion.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `inactive_account_warnings`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `threshold_days` | `INTEGER` | NO | — |  | No | — | `threshold_days` field stored on `inactive_account_warnings`. |
| `sent_at` | `REAL` | NO | — |  | No | — | `sent_at` field stored on `inactive_account_warnings`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## interview_experience_helpful_votes

Stores `interview_experience_helpful_votes` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `interview_experience_helpful_votes`. |
| `experience_id` | `TEXT` | NO | — |  | No | — | `experience_id` field stored on `interview_experience_helpful_votes`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## interview_experiences

Student-submitted campus interview experience reports and moderation state.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `interview_experiences`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `candidate_name` | `TEXT` | NO | `'Anonymous Candidate'` |  | No | — | `candidate_name` field stored on `interview_experiences`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `interview_experiences`. |
| `role_title` | `TEXT` | NO | — |  | No | — | `role_title` field stored on `interview_experiences`. |
| `interview_date` | `TEXT` | NO | — |  | No | — | `interview_date` field stored on `interview_experiences`. |
| `rounds_json` | `TEXT` | NO | — |  | No | — | `rounds_json` field stored on `interview_experiences`. |
| `overall_verdict` | `TEXT` | NO | `'Offer'` |  | No | — | `overall_verdict` field stored on `interview_experiences`. |
| `difficulty_level` | `TEXT` | NO | `'Medium'` |  | No | — | `difficulty_level` field stored on `interview_experiences`. |
| `tips_and_preparation` | `TEXT` | YES | — |  | No | — | `tips_and_preparation` field stored on `interview_experiences`. |
| `helpful_count` | `INTEGER` | NO | `0` |  | No | — | `helpful_count` field stored on `interview_experiences`. |
| `reported_flag` | `INTEGER` | NO | `0` |  | No | — | `reported_flag` field stored on `interview_experiences`. |
| `report_reason` | `TEXT` | YES | — |  | No | — | `report_reason` field stored on `interview_experiences`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `moderated_by` | `TEXT` | YES | — |  | No | — | `moderated_by` field stored on `interview_experiences`. |
| `moderation_notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `moderated_at` | `TIMESTAMP` | YES | — |  | No | — | `moderated_at` field stored on `interview_experiences`. |

## interview_flashcard_reviews

Stores `interview_flashcard_reviews` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `interview_flashcard_reviews`. |
| `card_id` | `INTEGER` | NO | — |  | No | — | References `interview_flashcards.id`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `rating` | `INTEGER` | NO | — |  | No | — | `rating` field stored on `interview_flashcard_reviews`. |
| `interval_days` | `INTEGER` | NO | — |  | No | — | `interval_days` field stored on `interview_flashcard_reviews`. |
| `ease_factor` | `REAL` | NO | — |  | No | — | `ease_factor` field stored on `interview_flashcard_reviews`. |
| `reviewed_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `reviewed_at` field stored on `interview_flashcard_reviews`. |

## interview_flashcards

Stores `interview_flashcards` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `interview_flashcards`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_hash` | `TEXT` | NO | — |  | No | — | `question_hash` field stored on `interview_flashcards`. |
| `question` | `TEXT` | NO | — |  | No | — | `question` field stored on `interview_flashcards`. |
| `category` | `TEXT` | YES | `'Interview'` |  | No | — | `category` field stored on `interview_flashcards`. |
| `topic` | `TEXT` | YES | `'General'` |  | No | — | `topic` field stored on `interview_flashcards`. |
| `difficulty` | `TEXT` | YES | `'Medium'` |  | No | — | `difficulty` field stored on `interview_flashcards`. |
| `model_answer` | `TEXT` | YES | `''` |  | No | — | `model_answer` field stored on `interview_flashcards`. |
| `key_points` | `TEXT` | YES | `'[]'` |  | No | — | `key_points` field stored on `interview_flashcards`. |
| `source_score` | `REAL` | YES | — |  | No | — | `source_score` field stored on `interview_flashcards`. |
| `repetition_number` | `INTEGER` | YES | `0` |  | No | — | `repetition_number` field stored on `interview_flashcards`. |
| `ease_factor` | `REAL` | YES | `2.5` |  | No | — | `ease_factor` field stored on `interview_flashcards`. |
| `interval_days` | `INTEGER` | YES | `1` |  | No | — | `interval_days` field stored on `interview_flashcards`. |
| `next_review_at` | `TIMESTAMP` | NO | — |  | No | — | `next_review_at` field stored on `interview_flashcards`. |
| `last_reviewed_at` | `TIMESTAMP` | YES | — |  | No | — | `last_reviewed_at` field stored on `interview_flashcards`. |
| `status` | `TEXT` | YES | `'active'` |  | No | — | `status` field stored on `interview_flashcards`. |
| `review_count` | `INTEGER` | YES | `0` |  | No | — | `review_count` field stored on `interview_flashcards`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## interview_preparation_notes

Stores `interview_preparation_notes` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `interview_preparation_notes`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `interview_preparation_notes`. |
| `description` | `TEXT` | NO | — |  | No | — | `description` field stored on `interview_preparation_notes`. |
| `category` | `TEXT` | NO | `'Technical'` |  | No | — | `category` field stored on `interview_preparation_notes`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## interview_recovery_sessions

Stores `interview_recovery_sessions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `session_key` | `TEXT` | YES | — | YES | No | — | Primary key for `interview_recovery_sessions`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | `analysis_id` field stored on `interview_recovery_sessions`. |
| `current_question_index` | `INTEGER` | YES | `0` |  | No | — | `current_question_index` field stored on `interview_recovery_sessions`. |
| `current_question_text` | `TEXT` | YES | — |  | No | — | `current_question_text` field stored on `interview_recovery_sessions`. |
| `draft_answer` | `TEXT` | YES | — |  | No | — | `draft_answer` field stored on `interview_recovery_sessions`. |
| `last_saved_at` | `TEXT` | NO | — |  | No | — | `last_saved_at` field stored on `interview_recovery_sessions`. |

## interview_session_state

Stores `interview_session_state` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `session_id` | `TEXT` | YES | — | YES | No | — | Primary key for `interview_session_state`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | References `analyses.id`. |
| `status` | `TEXT` | NO | `'In Progress'` |  | No | — | `status` field stored on `interview_session_state`. |
| `current_question_index` | `INTEGER` | NO | `0` |  | No | — | `current_question_index` field stored on `interview_session_state`. |
| `total_questions` | `INTEGER` | NO | `0` |  | No | — | `total_questions` field stored on `interview_session_state`. |
| `saved_draft_answer` | `TEXT` | YES | — |  | No | — | `saved_draft_answer` field stored on `interview_session_state`. |
| `last_paused_at` | `TIMESTAMP` | YES | — |  | No | — | `last_paused_at` field stored on `interview_session_state`. |
| `last_resumed_at` | `TIMESTAMP` | YES | — |  | No | — | `last_resumed_at` field stored on `interview_session_state`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## interviews

Interactive mock interview sessions, generated questions, candidate answers, scores, and completion state.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `interviews`. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | References `analyses.id`. |
| `current_question_index` | `INTEGER` | NO | `0` |  | No | — | `current_question_index` field stored on `interviews`. |
| `questions_json` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `answers_json` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `completed` | `INTEGER` | NO | `0` |  | No | — | `completed` field stored on `interviews`. |

## job_application_activity_timeline

Stores `job_application_activity_timeline` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `job_application_activity_timeline`. |
| `application_id` | `TEXT` | NO | — |  | No | — | `application_id` field stored on `job_application_activity_timeline`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `event_type` | `TEXT` | NO | `'status_change'` |  | No | — | `event_type` field stored on `job_application_activity_timeline`. |
| `previous_status` | `TEXT` | YES | — |  | No | — | `previous_status` field stored on `job_application_activity_timeline`. |
| `new_status` | `TEXT` | NO | — |  | No | — | `new_status` field stored on `job_application_activity_timeline`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## job_application_contacts

Recruiter contact details and follow-up notes associated with tracked job applications.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `job_application_contacts`. |
| `application_id` | `TEXT` | NO | — |  | No | — | References `job_applications.id`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `name` | `TEXT` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `role` | `TEXT` | YES | — |  | No | — | `role` field stored on `job_application_contacts`. |
| `email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `phone` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Telephone number supplied by user. |
| `linkedin_url` | `TEXT` | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## job_applications

Student job application tracker entries including company, role, status stage, notes, and deadlines.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `job_applications`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `job_applications`. |
| `role_title` | `TEXT` | NO | — |  | No | — | `role_title` field stored on `job_applications`. |
| `status` | `TEXT` | NO | `'Applied'` |  | No | — | `status` field stored on `job_applications`. |
| `application_date` | `TEXT` | NO | — |  | No | — | `application_date` field stored on `job_applications`. |
| `job_url` | `TEXT` | YES | — |  | No | — | `job_url` field stored on `job_applications`. |
| `job_description` | `TEXT` | YES | — |  | No | — | `job_description` field stored on `job_applications`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `location` | `TEXT` | YES | `'Remote'` |  | No | — | `location` field stored on `job_applications`. |
| `job_type` | `TEXT` | YES | `'Full-Time'` |  | No | — | `job_type` field stored on `job_applications`. |
| `experience_level` | `TEXT` | YES | `'Entry-Level'` |  | No | — | `experience_level` field stored on `job_applications`. |
| `deadline_date` | `TEXT` | YES | — |  | No | — | `deadline_date` field stored on `job_applications`. |
| `resume_analysis_id` | `TEXT` | YES | — |  | No | — | `resume_analysis_id` field stored on `job_applications`. |
| `resume_filename` | `TEXT` | YES | — |  | No | — | `resume_filename` field stored on `job_applications`. |
| `resume_version` | `INTEGER` | YES | — |  | No | — | `resume_version` field stored on `job_applications`. |
| `job_description_snapshot` | `TEXT` | YES | — |  | No | — | `job_description_snapshot` field stored on `job_applications`. |
| `tags` | `TEXT` | YES | `''` |  | No | — | `tags` field stored on `job_applications`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `scheduled_at_utc` | `TEXT` | YES | — |  | No | — | `scheduled_at_utc` field stored on `job_applications`. |
| `duration_minutes` | `INTEGER` | YES | `60` |  | No | — | `duration_minutes` field stored on `job_applications`. |
| `is_archived` | `INTEGER` | YES | `0` |  | No | — | `is_archived` field stored on `job_applications`. |
| `cycle_number` | `INTEGER` | YES | `1` |  | No | — | `cycle_number` field stored on `job_applications`. |

## mock_assessment_attempts

Stores `mock_assessment_attempts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `mock_assessment_attempts`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `pattern_id` | `TEXT` | NO | — |  | No | — | `pattern_id` field stored on `mock_assessment_attempts`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `mock_assessment_attempts`. |
| `status` | `TEXT` | NO | `'in_progress'` |  | No | — | `status` field stored on `mock_assessment_attempts`. |
| `allow_pause` | `INTEGER` | NO | `0` |  | No | — | `allow_pause` field stored on `mock_assessment_attempts`. |
| `allow_back_navigation` | `INTEGER` | NO | `0` |  | No | — | `allow_back_navigation` field stored on `mock_assessment_attempts`. |
| `total_questions` | `INTEGER` | NO | `0` |  | No | — | `total_questions` field stored on `mock_assessment_attempts`. |
| `total_correct` | `INTEGER` | NO | `0` |  | No | — | `total_correct` field stored on `mock_assessment_attempts`. |
| `overall_score_pct` | `REAL` | NO | `0.0` |  | No | — | `overall_score_pct` field stored on `mock_assessment_attempts`. |
| `total_time_used_seconds` | `INTEGER` | NO | `0` |  | No | — | `total_time_used_seconds` field stored on `mock_assessment_attempts`. |
| `section_summary_json` | `TEXT` | NO | `'[]'` |  | No | — | `section_summary_json` field stored on `mock_assessment_attempts`. |
| `results_json` | `TEXT` | NO | `'{}'` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `started_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `started_at` field stored on `mock_assessment_attempts`. |
| `submitted_at` | `TIMESTAMP` | YES | — |  | No | — | `submitted_at` field stored on `mock_assessment_attempts`. |

## multi_role_comparisons

Stores `multi_role_comparisons` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `multi_role_comparisons`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resume_snippet` | `TEXT` | YES | — |  | No | — | `resume_snippet` field stored on `multi_role_comparisons`. |
| `roles_json` | `TEXT` | NO | — |  | No | — | `roles_json` field stored on `multi_role_comparisons`. |
| `comparison_results_json` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## notification_delivery_logs

Stores `notification_delivery_logs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `notification_delivery_logs`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `channel` | `TEXT` | NO | — |  | No | — | `channel` field stored on `notification_delivery_logs`. |
| `masked_recipient` | `TEXT` | NO | — |  | No | — | `masked_recipient` field stored on `notification_delivery_logs`. |
| `template_name` | `TEXT` | NO | — |  | No | — | `template_name` field stored on `notification_delivery_logs`. |
| `subject` | `TEXT` | NO | — |  | No | — | `subject` field stored on `notification_delivery_logs`. |
| `status` | `TEXT` | NO | — |  | No | — | `status` field stored on `notification_delivery_logs`. |
| `error_summary` | `TEXT` | YES | — |  | No | — | `error_summary` field stored on `notification_delivery_logs`. |
| `dispatched_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | `dispatched_at` field stored on `notification_delivery_logs`. |
| `latency_ms` | `INTEGER` | YES | `0` |  | No | — | `latency_ms` field stored on `notification_delivery_logs`. |

## output_prediction_attempts

Stores `output_prediction_attempts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `output_prediction_attempts`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_id` | `TEXT` | NO | — |  | No | — | `question_id` field stored on `output_prediction_attempts`. |
| `language` | `TEXT` | NO | — |  | No | — | `language` field stored on `output_prediction_attempts`. |
| `topic` | `TEXT` | NO | — |  | No | — | `topic` field stored on `output_prediction_attempts`. |
| `difficulty` | `TEXT` | NO | — |  | No | — | `difficulty` field stored on `output_prediction_attempts`. |
| `submitted_answer` | `TEXT` | NO | `''` |  | No | — | `submitted_answer` field stored on `output_prediction_attempts`. |
| `is_correct` | `INTEGER` | NO | `0` |  | No | — | `is_correct` field stored on `output_prediction_attempts`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## password_reset_tokens

Short-lived tokens issued for self-service password resets.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `password_reset_tokens`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `token_hash` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `expires_at` | `INTEGER` | NO | — |  | No | — | `expires_at` field stored on `password_reset_tokens`. |
| `used_at` | `INTEGER` | YES | `NULL` |  | No | — | `used_at` field stored on `password_reset_tokens`. |
| `created_at` | `INTEGER` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## peer_accountability_groups

Stores `peer_accountability_groups` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `peer_accountability_groups`. |
| `name` | `TEXT` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `description` | `TEXT` | YES | — |  | No | — | `description` field stored on `peer_accountability_groups`. |
| `creator_student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `invite_code` | `TEXT` | NO | — |  | No | — | `invite_code` field stored on `peer_accountability_groups`. |
| `is_private` | `INTEGER` | YES | `1` |  | No | — | `is_private` field stored on `peer_accountability_groups`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## peer_feedback_requests

Stores `peer_feedback_requests` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `peer_feedback_requests`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `session_id` | `TEXT` | NO | — |  | No | — | `session_id` field stored on `peer_feedback_requests`. |
| `share_token` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `role_title` | `TEXT` | NO | — |  | No | — | `role_title` field stored on `peer_feedback_requests`. |
| `question_count` | `INTEGER` | YES | `1` |  | No | — | `question_count` field stored on `peer_feedback_requests`. |
| `sanitized_transcript` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `status` | `TEXT` | YES | `'active'` |  | No | — | `status` field stored on `peer_feedback_requests`. |
| `expires_at` | `TIMESTAMP` | NO | — |  | No | — | `expires_at` field stored on `peer_feedback_requests`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## peer_feedback_submissions

Stores `peer_feedback_submissions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `peer_feedback_submissions`. |
| `share_token` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `peer_user_id` | `TEXT` | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `technical_rating` | `INTEGER` | NO | — |  | No | — | `technical_rating` field stored on `peer_feedback_submissions`. |
| `communication_rating` | `INTEGER` | NO | — |  | No | — | `communication_rating` field stored on `peer_feedback_submissions`. |
| `conciseness_rating` | `INTEGER` | NO | — |  | No | — | `conciseness_rating` field stored on `peer_feedback_submissions`. |
| `positive_feedback` | `TEXT` | NO | — |  | No | — | `positive_feedback` field stored on `peer_feedback_submissions`. |
| `constructive_critique` | `TEXT` | NO | — |  | No | — | `constructive_critique` field stored on `peer_feedback_submissions`. |
| `submitted_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `peer_feedback_submissions`. |

## peer_group_goals

Stores `peer_group_goals` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `peer_group_goals`. |
| `group_id` | `TEXT` | NO | — |  | No | — | References `peer_accountability_groups.id`. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `peer_group_goals`. |
| `category` | `TEXT` | NO | `'general'` |  | No | — | `category` field stored on `peer_group_goals`. |
| `target_count` | `INTEGER` | YES | `1` |  | No | — | `target_count` field stored on `peer_group_goals`. |
| `target_date` | `TEXT` | YES | — |  | No | — | `target_date` field stored on `peer_group_goals`. |
| `description` | `TEXT` | YES | — |  | No | — | `description` field stored on `peer_group_goals`. |
| `created_by_student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## peer_group_member_progress

Stores `peer_group_member_progress` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `peer_group_member_progress`. |
| `goal_id` | `TEXT` | NO | — |  | No | — | References `peer_group_goals.id`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `completed_count` | `INTEGER` | YES | `0` |  | No | — | `completed_count` field stored on `peer_group_member_progress`. |
| `is_completed` | `INTEGER` | YES | `0` |  | No | — | `is_completed` field stored on `peer_group_member_progress`. |
| `completed_at` | `TIMESTAMP` | YES | — |  | No | — | `completed_at` field stored on `peer_group_member_progress`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## peer_group_members

Stores `peer_group_members` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `peer_group_members`. |
| `group_id` | `TEXT` | NO | — |  | No | — | References `peer_accountability_groups.id`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `display_name` | `TEXT` | NO | — |  | No | — | `display_name` field stored on `peer_group_members`. |
| `role` | `TEXT` | NO | `'member'` |  | No | — | `role` field stored on `peer_group_members`. |
| `share_progress` | `INTEGER` | YES | `1` |  | No | — | `share_progress` field stored on `peer_group_members`. |
| `joined_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `joined_at` field stored on `peer_group_members`. |

## peer_mock_scorecards

Stores `peer_mock_scorecards` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `peer_mock_scorecards`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `interviewee_name` | `TEXT` | NO | — |  | No | — | `interviewee_name` field stored on `peer_mock_scorecards`. |
| `interviewer_name` | `TEXT` | NO | — |  | No | — | `interviewer_name` field stored on `peer_mock_scorecards`. |
| `problem_title` | `TEXT` | NO | — |  | No | — | `problem_title` field stored on `peer_mock_scorecards`. |
| `round_type` | `TEXT` | NO | — |  | No | — | `round_type` field stored on `peer_mock_scorecards`. |
| `session_date` | `TEXT` | NO | — |  | No | — | `session_date` field stored on `peer_mock_scorecards`. |
| `ratings_json` | `TEXT` | NO | — |  | No | — | `ratings_json` field stored on `peer_mock_scorecards`. |
| `strengths` | `TEXT` | NO | `''` |  | No | — | `strengths` field stored on `peer_mock_scorecards`. |
| `action_items` | `TEXT` | NO | `''` |  | No | — | `action_items` field stored on `peer_mock_scorecards`. |
| `total_score` | `INTEGER` | NO | — |  | No | — | `total_score` field stored on `peer_mock_scorecards`. |
| `max_score` | `INTEGER` | NO | — |  | No | — | `max_score` field stored on `peer_mock_scorecards`. |
| `readiness_band` | `TEXT` | NO | — |  | No | — | `readiness_band` field stored on `peer_mock_scorecards`. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## pending_email_changes

Pending email change requests holding confirmation and security cancellation tokens before confirmation.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `pending_email_changes`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `old_email` | `TEXT` | NO | — |  | **Yes** (Contact Info) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `new_email` | `TEXT` | NO | — |  | **Yes** (Contact Info) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `token_hash` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `cancel_token_hash` | `TEXT` | YES | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `expires_at` | `INTEGER` | NO | — |  | No | — | `expires_at` field stored on `pending_email_changes`. |
| `used_at` | `INTEGER` | YES | — |  | No | — | `used_at` field stored on `pending_email_changes`. |
| `reverted_at` | `INTEGER` | YES | — |  | No | — | `reverted_at` field stored on `pending_email_changes`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## placement_applications

Stores `placement_applications` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `placement_applications`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company` | `TEXT` | NO | — |  | No | — | `company` field stored on `placement_applications`. |
| `role` | `TEXT` | NO | — |  | No | — | `role` field stored on `placement_applications`. |
| `link` | `TEXT` | YES | — |  | No | — | `link` field stored on `placement_applications`. |
| `deadline` | `TEXT` | YES | — |  | No | — | `deadline` field stored on `placement_applications`. |
| `status` | `TEXT` | NO | `'saved'` |  | No | — | `status` field stored on `placement_applications`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## placement_cell_batches

Stores `placement_cell_batches` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `placement_cell_batches`. |
| `batch_name` | `TEXT` | NO | — |  | No | — | `batch_name` field stored on `placement_cell_batches`. |
| `status` | `TEXT` | NO | `'pending'` |  | No | — | `status` field stored on `placement_cell_batches`. |
| `consent_confirmed` | `INTEGER` | NO | `1` |  | No | — | `consent_confirmed` field stored on `placement_cell_batches`. |
| `total_files` | `INTEGER` | NO | `0` |  | No | — | `total_files` field stored on `placement_cell_batches`. |
| `processed_count` | `INTEGER` | NO | `0` |  | No | — | `processed_count` field stored on `placement_cell_batches`. |
| `failed_count` | `INTEGER` | NO | `0` |  | No | — | `failed_count` field stored on `placement_cell_batches`. |
| `average_score` | `REAL` | YES | `0.0` |  | No | — | `average_score` field stored on `placement_cell_batches`. |
| `score_distribution` | `TEXT` | YES | — |  | No | — | `score_distribution` field stored on `placement_cell_batches`. |
| `common_missing_skills` | `TEXT` | YES | — |  | No | — | `common_missing_skills` field stored on `placement_cell_batches`. |
| `failed_files` | `TEXT` | YES | — |  | No | — | `failed_files` field stored on `placement_cell_batches`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `completed_at` | `TIMESTAMP` | YES | — |  | No | — | `completed_at` field stored on `placement_cell_batches`. |

## placement_document_vault

Stores `placement_document_vault` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `placement_document_vault`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `placement_document_vault`. |
| `category` | `TEXT` | NO | — |  | No | — | `category` field stored on `placement_document_vault`. |
| `status` | `TEXT` | NO | `'pending'` |  | No | — | `status` field stored on `placement_document_vault`. |
| `requirement_note` | `TEXT` | NO | `''` |  | No | — | `requirement_note` field stored on `placement_document_vault`. |
| `is_custom` | `INTEGER` | NO | `0` |  | No | — | `is_custom` field stored on `placement_document_vault`. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## preparation_activity_log

Stores `preparation_activity_log` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `preparation_activity_log`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `activity_date` | `TEXT` | NO | — |  | No | — | `activity_date` field stored on `preparation_activity_log`. |
| `activity_type` | `TEXT` | NO | — |  | No | — | `activity_type` field stored on `preparation_activity_log`. |
| `metadata_json` | `TEXT` | YES | `'{}'` |  | No | — | `metadata_json` field stored on `preparation_activity_log`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## preparation_calendar_events

Stores `preparation_calendar_events` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `preparation_calendar_events`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `preparation_calendar_events`. |
| `event_type` | `TEXT` | NO | `'preparation'` |  | No | — | `event_type` field stored on `preparation_calendar_events`. |
| `event_date` | `TEXT` | NO | — |  | No | — | `event_date` field stored on `preparation_calendar_events`. |
| `event_time` | `TEXT` | YES | — |  | No | — | `event_time` field stored on `preparation_calendar_events`. |
| `company_name` | `TEXT` | YES | — |  | No | — | `company_name` field stored on `preparation_calendar_events`. |
| `description` | `TEXT` | YES | — |  | No | — | `description` field stored on `preparation_calendar_events`. |
| `priority` | `TEXT` | NO | `'Medium'` |  | No | — | `priority` field stored on `preparation_calendar_events`. |
| `completed` | `INTEGER` | NO | `0` |  | No | — | `completed` field stored on `preparation_calendar_events`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `start_at_utc` | `TEXT` | YES | — |  | No | — | `start_at_utc` field stored on `preparation_calendar_events`. |
| `end_at_utc` | `TEXT` | YES | — |  | No | — | `end_at_utc` field stored on `preparation_calendar_events`. |
| `duration_minutes` | `INTEGER` | YES | `60` |  | No | — | `duration_minutes` field stored on `preparation_calendar_events`. |
| `source_timezone` | `TEXT` | YES | `'UTC'` |  | No | — | `source_timezone` field stored on `preparation_calendar_events`. |

## preparation_goals

Stores `preparation_goals` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `preparation_goals`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `goal_title` | `TEXT` | NO | — |  | No | — | `goal_title` field stored on `preparation_goals`. |
| `target_role` | `TEXT` | NO | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_date` | `DATE` | NO | — |  | No | — | `target_date` field stored on `preparation_goals`. |
| `target_coding_problems` | `INTEGER` | YES | `50` |  | No | — | `target_coding_problems` field stored on `preparation_goals`. |
| `completed_coding_problems` | `INTEGER` | YES | `0` |  | No | — | `completed_coding_problems` field stored on `preparation_goals`. |
| `target_mock_interviews` | `INTEGER` | YES | `5` |  | No | — | `target_mock_interviews` field stored on `preparation_goals`. |
| `completed_mock_interviews` | `INTEGER` | YES | `0` |  | No | — | `completed_mock_interviews` field stored on `preparation_goals`. |
| `resume_completed` | `INTEGER` | YES | `0` |  | No | — | `resume_completed` field stored on `preparation_goals`. |
| `status` | `TEXT` | YES | `'ACTIVE'` |  | No | — | `status` field stored on `preparation_goals`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## preparation_snapshots

Stores `preparation_snapshots` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `preparation_snapshots`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `label` | `TEXT` | NO | — |  | No | — | `label` field stored on `preparation_snapshots`. |
| `ats_score` | `INTEGER` | YES | `0` |  | No | — | `ats_score` field stored on `preparation_snapshots`. |
| `coding_score` | `INTEGER` | YES | `0` |  | No | — | `coding_score` field stored on `preparation_snapshots`. |
| `interview_score` | `INTEGER` | YES | `0` |  | No | — | `interview_score` field stored on `preparation_snapshots`. |
| `skill_gaps_count` | `INTEGER` | YES | `0` |  | No | — | `skill_gaps_count` field stored on `preparation_snapshots`. |
| `matched_skills_count` | `INTEGER` | YES | `0` |  | No | — | `matched_skills_count` field stored on `preparation_snapshots`. |
| `snapshot_data` | `TEXT` | NO | — |  | No | — | `snapshot_data` field stored on `preparation_snapshots`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## public_portfolio_reports

Stores `public_portfolio_reports` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `public_portfolio_reports`. |
| `portfolio_id` | `TEXT` | NO | — |  | No | — | `portfolio_id` field stored on `public_portfolio_reports`. |
| `slug` | `TEXT` | NO | — |  | No | — | `slug` field stored on `public_portfolio_reports`. |
| `reason` | `TEXT` | NO | `'inappropriate'` |  | No | — | `reason` field stored on `public_portfolio_reports`. |
| `details` | `TEXT` | NO | `''` |  | No | — | `details` field stored on `public_portfolio_reports`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## public_portfolios

Stores `public_portfolios` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `public_portfolios`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `slug` | `TEXT` | NO | — |  | No | — | `slug` field stored on `public_portfolios`. |
| `is_published` | `INTEGER` | NO | `0` |  | No | — | `is_published` field stored on `public_portfolios`. |
| `allow_indexing` | `INTEGER` | NO | `0` |  | No | — | `allow_indexing` field stored on `public_portfolios`. |
| `show_name` | `INTEGER` | NO | `1` |  | No | — | `show_name` field stored on `public_portfolios`. |
| `show_headline` | `INTEGER` | NO | `1` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `show_skills` | `INTEGER` | NO | `1` |  | No | — | `show_skills` field stored on `public_portfolios`. |
| `show_projects` | `INTEGER` | NO | `1` |  | No | — | `show_projects` field stored on `public_portfolios`. |
| `show_achievements` | `INTEGER` | NO | `1` |  | No | — | `show_achievements` field stored on `public_portfolios`. |
| `show_contact` | `INTEGER` | NO | `0` |  | No | — | `show_contact` field stored on `public_portfolios`. |
| `display_name` | `TEXT` | NO | `''` |  | No | — | `display_name` field stored on `public_portfolios`. |
| `headline` | `TEXT` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `skills_json` | `TEXT` | NO | `'[]'` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `projects_json` | `TEXT` | NO | `'[]'` |  | No | — | `projects_json` field stored on `public_portfolios`. |
| `achievements_json` | `TEXT` | NO | `'[]'` |  | No | — | `achievements_json` field stored on `public_portfolios`. |
| `contact_email` | `TEXT` | NO | `''` |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `contact_links_json` | `TEXT` | NO | `'[]'` |  | No | — | `contact_links_json` field stored on `public_portfolios`. |
| `published_at` | `TIMESTAMP` | YES | — |  | No | — | `published_at` field stored on `public_portfolios`. |
| `unpublished_at` | `TIMESTAMP` | YES | — |  | No | — | `unpublished_at` field stored on `public_portfolios`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## reading_comfort_preferences

Stores `reading_comfort_preferences` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `font_size_step` | `INTEGER` | NO | `2` |  | No | — | `font_size_step` field stored on `reading_comfort_preferences`. |
| `line_spacing` | `REAL` | NO | `1.6` |  | No | — | `line_spacing` field stored on `reading_comfort_preferences`. |
| `letter_spacing` | `REAL` | NO | `0.0` |  | No | — | `letter_spacing` field stored on `reading_comfort_preferences`. |
| `dyslexic_font` | `INTEGER` | NO | `0` |  | No | — | `dyslexic_font` field stored on `reading_comfort_preferences`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## recently_viewed_jobs

Stores `recently_viewed_jobs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `recently_viewed_jobs`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `job_id` | `TEXT` | NO | — |  | No | — | `job_id` field stored on `recently_viewed_jobs`. |
| `job_title` | `TEXT` | YES | `''` |  | No | — | `job_title` field stored on `recently_viewed_jobs`. |
| `company` | `TEXT` | YES | `''` |  | No | — | `company` field stored on `recently_viewed_jobs`. |
| `company_name` | `TEXT` | YES | `''` |  | No | — | `company_name` field stored on `recently_viewed_jobs`. |
| `role_title` | `TEXT` | YES | `''` |  | No | — | `role_title` field stored on `recently_viewed_jobs`. |
| `location` | `TEXT` | YES | — |  | No | — | `location` field stored on `recently_viewed_jobs`. |
| `salary` | `TEXT` | YES | — |  | No | — | `salary` field stored on `recently_viewed_jobs`. |
| `salary_range` | `TEXT` | YES | — |  | No | — | `salary_range` field stored on `recently_viewed_jobs`. |
| `apply_url` | `TEXT` | YES | — |  | No | — | `apply_url` field stored on `recently_viewed_jobs`. |
| `experience_level` | `TEXT` | YES | — |  | No | — | `experience_level` field stored on `recently_viewed_jobs`. |
| `match_score` | `INTEGER` | YES | `0` |  | No | — | `match_score` field stored on `recently_viewed_jobs`. |
| `source_url` | `TEXT` | YES | — |  | No | — | `source_url` field stored on `recently_viewed_jobs`. |
| `viewed_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `viewed_at` field stored on `recently_viewed_jobs`. |

## recommendation_dismissals

Stores `recommendation_dismissals` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `recommendation_dismissals`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `recommendation_id` | `TEXT` | NO | — |  | No | — | `recommendation_id` field stored on `recommendation_dismissals`. |
| `recommendation_type` | `TEXT` | NO | — |  | No | — | `recommendation_type` field stored on `recommendation_dismissals`. |
| `recommendation_title` | `TEXT` | NO | — |  | No | — | `recommendation_title` field stored on `recommendation_dismissals`. |
| `reason` | `TEXT` | NO | — |  | No | — | `reason` field stored on `recommendation_dismissals`. |
| `custom_notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `dismissed_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | `dismissed_at` field stored on `recommendation_dismissals`. |

## recruiter_contacts

Stores `recruiter_contacts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `recruiter_contacts`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `recruiter_name` | `TEXT` | NO | — |  | No | — | `recruiter_name` field stored on `recruiter_contacts`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `recruiter_contacts`. |
| `email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `phone` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Telephone number supplied by user. |
| `linkedin_url` | `TEXT` | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | External professional or portfolio URL. |
| `role_or_department` | `TEXT` | YES | `'Talent Acquisition'` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `last_contacted_date` | `TEXT` | YES | — |  | No | — | `last_contacted_date` field stored on `recruiter_contacts`. |
| `next_followup_date` | `TEXT` | YES | — |  | No | — | `next_followup_date` field stored on `recruiter_contacts`. |
| `interaction_channel` | `TEXT` | YES | `'LinkedIn'` |  | No | — | `interaction_channel` field stored on `recruiter_contacts`. |
| `status` | `TEXT` | YES | `'awaiting_reply'` |  | No | — | `status` field stored on `recruiter_contacts`. |
| `notes` | `TEXT` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## referral_contacts

Stores `referral_contacts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `referral_contacts`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `name` | `TEXT` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `role` | `TEXT` | NO | `''` |  | No | — | `role` field stored on `referral_contacts`. |
| `company` | `TEXT` | NO | — |  | No | — | `company` field stored on `referral_contacts`. |
| `source` | `TEXT` | NO | `''` |  | No | — | `source` field stored on `referral_contacts`. |
| `contact_link` | `TEXT` | NO | `''` |  | No | — | `contact_link` field stored on `referral_contacts`. |
| `outreach_status` | `TEXT` | NO | `'planned'` |  | No | — | `outreach_status` field stored on `referral_contacts`. |
| `next_follow_up_date` | `TEXT` | NO | `''` |  | No | — | `next_follow_up_date` field stored on `referral_contacts`. |
| `application_id` | `TEXT` | YES | — |  | No | — | `application_id` field stored on `referral_contacts`. |
| `notes` | `TEXT` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## referral_outreach

Stores `referral_outreach` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `referral_outreach`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `referrer_name` | `TEXT` | NO | — |  | No | — | `referrer_name` field stored on `referral_outreach`. |
| `company` | `TEXT` | NO | — |  | No | — | `company` field stored on `referral_outreach`. |
| `role` | `TEXT` | NO | — |  | No | — | `role` field stored on `referral_outreach`. |
| `job_id` | `TEXT` | NO | `''` |  | No | — | `job_id` field stored on `referral_outreach`. |
| `outreach_date` | `TEXT` | NO | `''` |  | No | — | `outreach_date` field stored on `referral_outreach`. |
| `status` | `TEXT` | NO | `'drafted'` |  | No | — | `status` field stored on `referral_outreach`. |
| `notes` | `TEXT` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## request_performance_metrics

Stores `request_performance_metrics` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `request_performance_metrics`. |
| `timestamp` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `method` | `TEXT` | NO | — |  | No | — | `method` field stored on `request_performance_metrics`. |
| `endpoint` | `TEXT` | YES | — |  | No | — | `endpoint` field stored on `request_performance_metrics`. |
| `path` | `TEXT` | NO | — |  | No | — | `path` field stored on `request_performance_metrics`. |
| `status_code` | `INTEGER` | YES | `200` |  | No | — | `status_code` field stored on `request_performance_metrics`. |
| `duration_ms` | `REAL` | NO | — |  | No | — | `duration_ms` field stored on `request_performance_metrics`. |
| `db_duration_ms` | `REAL` | YES | `0.0` |  | No | — | `db_duration_ms` field stored on `request_performance_metrics`. |
| `db_query_count` | `INTEGER` | YES | `0` |  | No | — | `db_query_count` field stored on `request_performance_metrics`. |
| `ai_duration_ms` | `REAL` | YES | `0.0` |  | No | — | `ai_duration_ms` field stored on `request_performance_metrics`. |
| `ai_call_count` | `INTEGER` | YES | `0` |  | No | — | `ai_call_count` field stored on `request_performance_metrics`. |
| `file_duration_ms` | `REAL` | YES | `0.0` |  | No | — | `file_duration_ms` field stored on `request_performance_metrics`. |
| `file_op_count` | `INTEGER` | YES | `0` |  | No | — | `file_op_count` field stored on `request_performance_metrics`. |
| `render_duration_ms` | `REAL` | YES | `0.0` |  | No | — | `render_duration_ms` field stored on `request_performance_metrics`. |
| `is_slow` | `INTEGER` | NO | `0` |  | No | — | `is_slow` field stored on `request_performance_metrics`. |
| `primary_bottleneck` | `TEXT` | NO | `'application'` |  | No | — | `primary_bottleneck` field stored on `request_performance_metrics`. |

## resume_upload_fingerprints

Stores `resume_upload_fingerprints` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `resume_upload_fingerprints`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `filename` | `TEXT` | NO | — |  | No | — | `filename` field stored on `resume_upload_fingerprints`. |
| `file_size` | `INTEGER` | NO | — |  | No | — | `file_size` field stored on `resume_upload_fingerprints`. |
| `sha256_hash` | `TEXT` | NO | — |  | No | — | `sha256_hash` field stored on `resume_upload_fingerprints`. |
| `content_fingerprint` | `TEXT` | YES | — |  | No | — | `content_fingerprint` field stored on `resume_upload_fingerprints`. |
| `uploaded_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | `uploaded_at` field stored on `resume_upload_fingerprints`. |

## resume_version_custom_labels

Stores `resume_version_custom_labels` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `resume_version_custom_labels`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resume_id` | `TEXT` | NO | — |  | No | — | `resume_id` field stored on `resume_version_custom_labels`. |
| `custom_label` | `TEXT` | NO | — |  | No | — | `custom_label` field stored on `resume_version_custom_labels`. |
| `color_tag` | `TEXT` | YES | `'primary'` |  | No | — | `color_tag` field stored on `resume_version_custom_labels`. |
| `change_notes` | `TEXT` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## resume_versions

Stores `resume_versions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `resume_versions`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `version_label` | `TEXT` | NO | — |  | No | — | `version_label` field stored on `resume_versions`. |
| `target_company` | `TEXT` | NO | `''` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_role` | `TEXT` | NO | `''` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `resume_text` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `word_count` | `INTEGER` | NO | — |  | No | — | `word_count` field stored on `resume_versions`. |
| `ats_score` | `REAL` | NO | — |  | No | — | `ats_score` field stored on `resume_versions`. |
| `notes` | `TEXT` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## saved_internships

Stores `saved_internships` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `saved_internships`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `internship_id` | `TEXT` | YES | — |  | No | — | `internship_id` field stored on `saved_internships`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `saved_internships`. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `saved_internships`. |
| `location` | `TEXT` | YES | — |  | No | — | `location` field stored on `saved_internships`. |
| `stipend` | `TEXT` | YES | — |  | No | — | `stipend` field stored on `saved_internships`. |
| `deadline` | `TEXT` | YES | — |  | No | — | `deadline` field stored on `saved_internships`. |
| `url` | `TEXT` | YES | — |  | No | — | `url` field stored on `saved_internships`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `saved_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `saved_at` field stored on `saved_internships`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## saved_job_descriptions

Stores `saved_job_descriptions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `saved_job_descriptions`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `saved_job_descriptions`. |
| `role_title` | `TEXT` | NO | — |  | No | — | `role_title` field stored on `saved_job_descriptions`. |
| `source` | `TEXT` | NO | — |  | No | — | `source` field stored on `saved_job_descriptions`. |
| `description` | `TEXT` | NO | — |  | No | — | `description` field stored on `saved_job_descriptions`. |
| `notes` | `TEXT` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## saved_question_explanations

Stores `saved_question_explanations` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `saved_question_explanations`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_id` | `TEXT` | NO | — |  | No | — | `question_id` field stored on `saved_question_explanations`. |
| `question_text` | `TEXT` | NO | — |  | No | — | `question_text` field stored on `saved_question_explanations`. |
| `topic` | `TEXT` | YES | `'General'` |  | No | — | `topic` field stored on `saved_question_explanations`. |
| `difficulty` | `TEXT` | YES | `'Intermediate'` |  | No | — | `difficulty` field stored on `saved_question_explanations`. |
| `main_idea` | `TEXT` | NO | — |  | No | — | `main_idea` field stored on `saved_question_explanations`. |
| `key_technical_terms` | `TEXT` | NO | — |  | No | — | `key_technical_terms` field stored on `saved_question_explanations`. |
| `common_mistakes` | `TEXT` | NO | — |  | No | — | `common_mistakes` field stored on `saved_question_explanations`. |
| `example_structure` | `TEXT` | NO | — |  | No | — | `example_structure` field stored on `saved_question_explanations`. |
| `sample_answer` | `TEXT` | NO | — |  | No | — | `sample_answer` field stored on `saved_question_explanations`. |
| `related_questions` | `TEXT` | NO | — |  | No | — | `related_questions` field stored on `saved_question_explanations`. |
| `is_ai_generated` | `INTEGER` | YES | `1` |  | No | — | `is_ai_generated` field stored on `saved_question_explanations`. |
| `is_custom_saved` | `INTEGER` | YES | `0` |  | No | — | `is_custom_saved` field stored on `saved_question_explanations`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## schedule_conflict_acknowledgements

Stores `schedule_conflict_acknowledgements` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `schedule_conflict_acknowledgements`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `conflict_key` | `TEXT` | NO | — |  | No | — | `conflict_key` field stored on `schedule_conflict_acknowledgements`. |
| `event_a_key` | `TEXT` | NO | `''` |  | No | — | `event_a_key` field stored on `schedule_conflict_acknowledgements`. |
| `event_b_key` | `TEXT` | NO | `''` |  | No | — | `event_b_key` field stored on `schedule_conflict_acknowledgements`. |
| `acknowledged_at` | `TIMESTAMP` | NO | `CURRENT_TIMESTAMP` |  | No | — | `acknowledged_at` field stored on `schedule_conflict_acknowledgements`. |

## schema_migrations

Tracks database schema migration versions applied to the database.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `version` | `TEXT` | YES | — | YES | No | — | Primary key for `schema_migrations`. |
| `applied_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `description` | `TEXT` | YES | — |  | No | — | `description` field stored on `schema_migrations`. |

## section_feedback

Stores `section_feedback` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `section_feedback`. |
| `section_name` | `TEXT` | NO | — |  | No | — | `section_name` field stored on `section_feedback`. |
| `rating` | `TEXT` | NO | — |  | No | — | `rating` field stored on `section_feedback`. |
| `prompt_version` | `TEXT` | NO | — |  | No | — | `prompt_version` field stored on `section_feedback`. |
| `reason` | `TEXT` | NO | `''` |  | No | — | `reason` field stored on `section_feedback`. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## secure_shared_reports

Stores `secure_shared_reports` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `secure_shared_reports`. |
| `token` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | References `analyses.id`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `is_active` | `INTEGER` | YES | `1` |  | No | — | `is_active` field stored on `secure_shared_reports`. |
| `view_count` | `INTEGER` | YES | `0` |  | No | — | `view_count` field stored on `secure_shared_reports`. |
| `expires_at` | `TIMESTAMP` | NO | — |  | No | — | `expires_at` field stored on `secure_shared_reports`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `revoked_at` | `TIMESTAMP` | YES | — |  | No | — | `revoked_at` field stored on `secure_shared_reports`. |
| `last_viewed_at` | `TIMESTAMP` | YES | — |  | No | — | `last_viewed_at` field stored on `secure_shared_reports`. |

## security_activity_log

Per-user account security audit log recording logins, password changes, 2FA updates, and anonymized IPs.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `security_activity_log`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Subnet Truncated + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `event_type` | `TEXT` | NO | — |  | No | — | `event_type` field stored on `security_activity_log`. |
| `description` | `TEXT` | NO | — |  | No | — | `description` field stored on `security_activity_log`. |
| `ip_masked` | `TEXT` | YES | — |  | No | — | `ip_masked` field stored on `security_activity_log`. |
| `user_agent_safe` | `TEXT` | YES | — |  | No | — | `user_agent_safe` field stored on `security_activity_log`. |
| `status` | `TEXT` | YES | `'Success'` |  | No | — | `status` field stored on `security_activity_log`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## security_settings

Stores `security_settings` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `setting_key` | `TEXT` | YES | — | YES | No | — | Primary key for `security_settings`. |
| `setting_value` | `TEXT` | NO | — |  | No | — | `setting_value` field stored on `security_settings`. |
| `updated_by` | `TEXT` | YES | — |  | No | — | `updated_by` field stored on `security_settings`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## shared_preparation_plans

Stores `shared_preparation_plans` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `shared_preparation_plans`. |
| `token` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `plan_title` | `TEXT` | NO | `'Placement Preparation Plan'` |  | No | — | `plan_title` field stored on `shared_preparation_plans`. |
| `mentor_name` | `TEXT` | YES | — |  | No | — | `mentor_name` field stored on `shared_preparation_plans`. |
| `mentor_email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `selected_goal_ids_json` | `TEXT` | NO | `'[]'` |  | No | — | `selected_goal_ids_json` field stored on `shared_preparation_plans`. |
| `is_active` | `INTEGER` | YES | `1` |  | No | — | `is_active` field stored on `shared_preparation_plans`. |
| `view_count` | `INTEGER` | YES | `0` |  | No | — | `view_count` field stored on `shared_preparation_plans`. |
| `expires_at` | `TIMESTAMP` | NO | — |  | No | — | `expires_at` field stored on `shared_preparation_plans`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `revoked_at` | `TIMESTAMP` | YES | — |  | No | — | `revoked_at` field stored on `shared_preparation_plans`. |
| `last_viewed_at` | `TIMESTAMP` | YES | — |  | No | — | `last_viewed_at` field stored on `shared_preparation_plans`. |

## shared_report_views

Stores `shared_report_views` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `shared_report_views`. |
| `share_id` | `TEXT` | NO | — |  | No | — | References `shared_reports.id`. |
| `viewed_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `viewed_at` field stored on `shared_report_views`. |
| `viewer_ip` | `TEXT` | YES | — |  | No | — | `viewer_ip` field stored on `shared_report_views`. |
| `user_agent` | `TEXT` | YES | — |  | **Yes** (Device Metadata) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Client browser or device metadata. |

## shared_reports

Stores `shared_reports` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `shared_reports`. |
| `analysis_id` | `TEXT` | NO | — |  | No | — | References `analyses.id`. |
| `student_id` | `TEXT` | NO | `'default_student'` |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `expires_at` | `TIMESTAMP` | NO | — |  | No | — | `expires_at` field stored on `shared_reports`. |
| `is_active` | `INTEGER` | NO | `1` |  | No | — | `is_active` field stored on `shared_reports`. |
| `access_code` | `TEXT` | YES | — |  | No | — | `access_code` field stored on `shared_reports`. |

## skill_quiz_attempts

Stores `skill_quiz_attempts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `skill_quiz_attempts`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `skill_key` | `TEXT` | NO | — |  | No | — | `skill_key` field stored on `skill_quiz_attempts`. |
| `skill_name` | `TEXT` | NO | — |  | No | — | `skill_name` field stored on `skill_quiz_attempts`. |
| `question_ids_json` | `TEXT` | NO | `'[]'` |  | No | — | `question_ids_json` field stored on `skill_quiz_attempts`. |
| `score` | `INTEGER` | YES | — |  | No | — | `score` field stored on `skill_quiz_attempts`. |
| `total_questions` | `INTEGER` | NO | `10` |  | No | — | `total_questions` field stored on `skill_quiz_attempts`. |
| `pass_mark` | `INTEGER` | NO | `7` |  | No | — | `pass_mark` field stored on `skill_quiz_attempts`. |
| `passed` | `INTEGER` | NO | `0` |  | No | — | `passed` field stored on `skill_quiz_attempts`. |
| `status` | `TEXT` | NO | `'started'` |  | No | — | `status` field stored on `skill_quiz_attempts`. |
| `started_at` | `TIMESTAMP` | NO | — |  | No | — | `started_at` field stored on `skill_quiz_attempts`. |
| `completed_at` | `TIMESTAMP` | YES | — |  | No | — | `completed_at` field stored on `skill_quiz_attempts`. |

## skill_verifications

Stores `skill_verifications` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `skill_verifications`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `skill_key` | `TEXT` | NO | — |  | No | — | `skill_key` field stored on `skill_verifications`. |
| `skill_name` | `TEXT` | NO | — |  | No | — | `skill_name` field stored on `skill_verifications`. |
| `quiz_id` | `TEXT` | NO | — |  | No | — | `quiz_id` field stored on `skill_verifications`. |
| `score` | `INTEGER` | NO | — |  | No | — | `score` field stored on `skill_verifications`. |
| `total_questions` | `INTEGER` | NO | `10` |  | No | — | `total_questions` field stored on `skill_verifications`. |
| `pass_mark` | `INTEGER` | NO | `7` |  | No | — | `pass_mark` field stored on `skill_verifications`. |
| `verified_at` | `TIMESTAMP` | NO | — |  | No | — | `verified_at` field stored on `skill_verifications`. |
| `expires_at` | `TIMESTAMP` | NO | — |  | No | — | `expires_at` field stored on `skill_verifications`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## soft_deleted_items

Stores `soft_deleted_items` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `soft_deleted_items`. |
| `undo_token` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `entity_type` | `TEXT` | NO | — |  | No | — | `entity_type` field stored on `soft_deleted_items`. |
| `entity_id` | `TEXT` | NO | — |  | No | — | `entity_id` field stored on `soft_deleted_items`. |
| `entity_title` | `TEXT` | NO | — |  | No | — | `entity_title` field stored on `soft_deleted_items`. |
| `original_data` | `JSON` | NO | — |  | No | — | `original_data` field stored on `soft_deleted_items`. |
| `deleted_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | `deleted_at` field stored on `soft_deleted_items`. |
| `expires_at` | `DATETIME` | NO | — |  | No | — | `expires_at` field stored on `soft_deleted_items`. |
| `restored` | `INTEGER` | YES | `0` |  | No | — | `restored` field stored on `soft_deleted_items`. |

## star_stories

Stores `star_stories` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `star_stories`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `star_stories`. |
| `competencies_json` | `TEXT` | NO | — |  | No | — | `competencies_json` field stored on `star_stories`. |
| `situation` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `task` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `action` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `result` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_achievement_badges

Stores `student_achievement_badges` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `student_achievement_badges`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `badge_id` | `TEXT` | NO | — |  | No | — | `badge_id` field stored on `student_achievement_badges`. |
| `earned_at` | `TIMESTAMP` | NO | `CURRENT_TIMESTAMP` |  | No | — | `earned_at` field stored on `student_achievement_badges`. |
| `is_public` | `INTEGER` | NO | `0` |  | No | — | `is_public` field stored on `student_achievement_badges`. |
| `evidence_summary` | `TEXT` | NO | `''` |  | No | — | `evidence_summary` field stored on `student_achievement_badges`. |

## student_action_card_dismissals

Stores `student_action_card_dismissals` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `dismissed_at` | `TIMESTAMP` | NO | — |  | No | — | `dismissed_at` field stored on `student_action_card_dismissals`. |
| `dismissed_until` | `TIMESTAMP` | NO | — |  | No | — | `dismissed_until` field stored on `student_action_card_dismissals`. |
| `action_id` | `TEXT` | YES | `''` |  | No | — | `action_id` field stored on `student_action_card_dismissals`. |

## student_batch_profiles

Stores `student_batch_profiles` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `student_batch_profiles`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `graduation_year` | `INTEGER` | NO | `2026` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `department` | `TEXT` | NO | `'Computer Science'` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `cgpa` | `REAL` | YES | `7.5` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `placement_status` | `TEXT` | YES | `'seeking'` |  | No | — | `placement_status` field stored on `student_batch_profiles`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_behavioural_stories

Stores `student_behavioural_stories` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `student_behavioural_stories`. |
| `story_id` | `TEXT` | NO | — |  | No | — | `story_id` field stored on `student_behavioural_stories`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `student_behavioural_stories`. |
| `situation` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `task` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `action` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `result` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `tags` | `TEXT` | NO | `'[]'` |  | No | — | `tags` field stored on `student_behavioural_stories`. |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_checklist_settings

Stores `student_checklist_settings` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `is_dismissed` | `INTEGER` | YES | `0` |  | No | — | `is_dismissed` field stored on `student_checklist_settings`. |
| `dismissed_until` | `DATETIME` | YES | — |  | No | — | `dismissed_until` field stored on `student_checklist_settings`. |
| `completed_banner_seen` | `INTEGER` | YES | `0` |  | No | — | `completed_banner_seen` field stored on `student_checklist_settings`. |

## student_coding_submissions

Stores `student_coding_submissions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `student_coding_submissions`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `problem_id` | `TEXT` | NO | — |  | No | — | `problem_id` field stored on `student_coding_submissions`. |
| `problem_title` | `TEXT` | NO | — |  | No | — | `problem_title` field stored on `student_coding_submissions`. |
| `difficulty` | `TEXT` | YES | `'Medium'` |  | No | — | `difficulty` field stored on `student_coding_submissions`. |
| `programming_language` | `TEXT` | NO | — |  | No | — | `programming_language` field stored on `student_coding_submissions`. |
| `solution_code` | `TEXT` | NO | — |  | No | — | `solution_code` field stored on `student_coding_submissions`. |
| `time_complexity` | `TEXT` | YES | — |  | No | — | `time_complexity` field stored on `student_coding_submissions`. |
| `space_complexity` | `TEXT` | YES | — |  | No | — | `space_complexity` field stored on `student_coding_submissions`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `is_passed` | `INTEGER` | YES | `1` |  | No | — | `is_passed` field stored on `student_coding_submissions`. |
| `submitted_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | `submitted_at` field stored on `student_coding_submissions`. |

## student_deadline_preferences

Stores `student_deadline_preferences` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `alert_lead_days` | `INTEGER` | NO | `3` |  | No | — | `alert_lead_days` field stored on `student_deadline_preferences`. |
| `email_alerts_enabled` | `INTEGER` | NO | `1` |  | No | — | `email_alerts_enabled` field stored on `student_deadline_preferences`. |
| `dashboard_alerts_enabled` | `INTEGER` | NO | `1` |  | No | — | `dashboard_alerts_enabled` field stored on `student_deadline_preferences`. |
| `urgency_threshold_hours` | `INTEGER` | NO | `24` |  | No | — | `urgency_threshold_hours` field stored on `student_deadline_preferences`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_hr_answers

Stores `student_hr_answers` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `student_hr_answers`. |
| `answer_id` | `TEXT` | NO | — |  | No | — | `answer_id` field stored on `student_hr_answers`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `question_id` | `TEXT` | NO | — |  | No | — | `question_id` field stored on `student_hr_answers`. |
| `question_text` | `TEXT` | NO | — |  | No | — | `question_text` field stored on `student_hr_answers`. |
| `answer_text` | `TEXT` | NO | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `word_count` | `INTEGER` | YES | `0` |  | No | — | `word_count` field stored on `student_hr_answers`. |
| `speaking_time_seconds` | `INTEGER` | YES | `0` |  | No | — | `speaking_time_seconds` field stored on `student_hr_answers`. |
| `ai_review_json` | `TEXT` | YES | `NULL` |  | No | — | `ai_review_json` field stored on `student_hr_answers`. |
| `created_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `DATETIME` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_invitations

Stores `student_invitations` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `student_invitations`. |
| `email` | `TEXT` | NO | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `name` | `TEXT` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display or person name. |
| `branch` | `TEXT` | YES | — |  | No | — | `branch` field stored on `student_invitations`. |
| `graduation_year` | `INTEGER` | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `token` | `TEXT` | NO | — |  | **Yes** (Auth / Verification Token) | [Short-Lived Token Expiry + Account Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `status` | `TEXT` | NO | `'sent'` |  | No | — | `status` field stored on `student_invitations`. |
| `created_by` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `expires_at` | `TIMESTAMP` | NO | — |  | No | — | `expires_at` field stored on `student_invitations`. |
| `accepted_at` | `TIMESTAMP` | YES | — |  | No | — | `accepted_at` field stored on `student_invitations`. |
| `accepted_by` | `TEXT` | YES | — |  | No | — | `accepted_by` field stored on `student_invitations`. |
| `revoked_at` | `TIMESTAMP` | YES | — |  | No | — | `revoked_at` field stored on `student_invitations`. |
| `revoked_by` | `TEXT` | YES | — |  | No | — | `revoked_by` field stored on `student_invitations`. |
| `resend_count` | `INTEGER` | YES | `0` |  | No | — | `resend_count` field stored on `student_invitations`. |
| `last_sent_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `last_sent_at` field stored on `student_invitations`. |

## student_job_offers

Stores `student_job_offers` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `student_job_offers`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `student_job_offers`. |
| `role_title` | `TEXT` | NO | — |  | No | — | `role_title` field stored on `student_job_offers`. |
| `location` | `TEXT` | YES | — |  | No | — | `location` field stored on `student_job_offers`. |
| `work_mode` | `TEXT` | YES | `'Hybrid'` |  | No | — | `work_mode` field stored on `student_job_offers`. |
| `base_salary` | `REAL` | NO | — |  | No | — | `base_salary` field stored on `student_job_offers`. |
| `bonus` | `REAL` | YES | `0` |  | No | — | `bonus` field stored on `student_job_offers`. |
| `equity_annual` | `REAL` | YES | `0` |  | No | — | `equity_annual` field stored on `student_job_offers`. |
| `benefits_summary` | `TEXT` | YES | — |  | No | — | `benefits_summary` field stored on `student_job_offers`. |
| `deadline_date` | `TEXT` | YES | — |  | No | — | `deadline_date` field stored on `student_job_offers`. |
| `status` | `TEXT` | YES | `'Pending Decision'` |  | No | — | `status` field stored on `student_job_offers`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_learning_resource_progress

Stores `student_learning_resource_progress` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `student_learning_resource_progress`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resource_id` | `TEXT` | NO | — |  | No | — | `resource_id` field stored on `student_learning_resource_progress`. |
| `skill_name` | `TEXT` | NO | — |  | No | — | `skill_name` field stored on `student_learning_resource_progress`. |
| `status` | `TEXT` | NO | `'not_started'` |  | No | — | `status` field stored on `student_learning_resource_progress`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_learning_resources

Stores `student_learning_resources` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `student_learning_resources`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `resource_id` | `TEXT` | NO | — |  | No | — | `resource_id` field stored on `student_learning_resources`. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `student_learning_resources`. |
| `category` | `TEXT` | NO | `'Core CS'` |  | No | — | `category` field stored on `student_learning_resources`. |
| `url` | `TEXT` | YES | — |  | No | — | `url` field stored on `student_learning_resources`. |
| `estimated_minutes` | `INTEGER` | YES | `30` |  | No | — | `estimated_minutes` field stored on `student_learning_resources`. |
| `time_spent_minutes` | `INTEGER` | YES | `0` |  | No | — | `time_spent_minutes` field stored on `student_learning_resources`. |
| `status` | `TEXT` | NO | `'not_started'` |  | No | — | `status` field stored on `student_learning_resources`. |
| `notes` | `TEXT` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `completed_at` | `TIMESTAMP` | YES | — |  | No | — | `completed_at` field stored on `student_learning_resources`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_notification_preferences

Stores `student_notification_preferences` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `student_notification_preferences`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `category` | `TEXT` | NO | — |  | No | — | `category` field stored on `student_notification_preferences`. |
| `enabled` | `BOOLEAN` | NO | `1` |  | No | — | `enabled` field stored on `student_notification_preferences`. |
| `email_enabled` | `BOOLEAN` | NO | `1` |  | No | — | `email_enabled` field stored on `student_notification_preferences`. |
| `in_app_enabled` | `BOOLEAN` | NO | `1` |  | No | — | `in_app_enabled` field stored on `student_notification_preferences`. |
| `frequency` | `TEXT` | NO | `'realtime'` |  | No | — | `frequency` field stored on `student_notification_preferences`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_outreach_drafts

Stores `student_outreach_drafts` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `student_outreach_drafts`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `template_key` | `TEXT` | NO | — |  | No | — | `template_key` field stored on `student_outreach_drafts`. |
| `target_company` | `TEXT` | NO | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_role` | `TEXT` | NO | `''` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `recipient_name` | `TEXT` | NO | `''` |  | No | — | `recipient_name` field stored on `student_outreach_drafts`. |
| `personal_detail` | `TEXT` | NO | — |  | No | — | `personal_detail` field stored on `student_outreach_drafts`. |
| `subject` | `TEXT` | NO | `''` |  | No | — | `subject` field stored on `student_outreach_drafts`. |
| `message_body` | `TEXT` | NO | — |  | No | — | `message_body` field stored on `student_outreach_drafts`. |
| `max_chars` | `INTEGER` | NO | — |  | No | — | `max_chars` field stored on `student_outreach_drafts`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_profiles

Candidate academic and career profile used for placement readiness, eligibility checks, and completion tracking.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Foreign key linking profile fields to the owning user account. |
| `full_name` | `TEXT` | YES | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's full name displayed on profile and exports. |
| `email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's profile contact email address. |
| `phone` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Optional student telephone number. |
| `department` | `TEXT` | YES | — |  | **Yes** (Academic Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's academic branch or department. |
| `grad_year` | `INTEGER` | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `cgpa` | `REAL` | YES | — |  | **Yes** (Academic Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Canonical 10-point CGPA score. |
| `backlogs` | `INTEGER` | YES | `0` |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_role` | `TEXT` | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `target_company` | `TEXT` | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `skills_json` | `TEXT` | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `linkedin_url` | `TEXT` | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's LinkedIn profile URL. |
| `github_url` | `TEXT` | YES | — |  | **Yes** (Social / Portfolio Link) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's GitHub profile URL. |
| `has_resume_uploaded` | `INTEGER` | YES | `0` |  | No | — | `has_resume_uploaded` field stored on `student_profiles`. |
| `college` | `TEXT` | YES | — |  | **Yes** (Academic Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Student's college or university name. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `grade_value` | `REAL` | YES | — |  | **Yes** (Academic & Career Profile) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Candidate academic or placement preference attribute. |
| `grade_scale` | `TEXT` | YES | `'cgpa_10'` |  | No | — | `grade_scale` field stored on `student_profiles`. |
| `cgpa_multiplier` | `REAL` | YES | `9.5` |  | No | — | `cgpa_multiplier` field stored on `student_profiles`. |

## student_resumes

Stored candidate resume versions and extracted text saved in the resume library.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `student_resumes`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `label` | `TEXT` | NO | — |  | No | — | `label` field stored on `student_resumes`. |
| `role_focus` | `TEXT` | NO | — |  | No | — | `role_focus` field stored on `student_resumes`. |
| `resume_filename` | `TEXT` | NO | — |  | No | — | `resume_filename` field stored on `student_resumes`. |
| `extracted_text` | `TEXT` | NO | — |  | No | — | `extracted_text` field stored on `student_resumes`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_setup_checklists

Stores `student_setup_checklists` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `student_setup_checklists`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `task_id` | `TEXT` | NO | — |  | No | — | `task_id` field stored on `student_setup_checklists`. |
| `is_completed` | `INTEGER` | YES | `0` |  | No | — | `is_completed` field stored on `student_setup_checklists`. |
| `completed_at` | `DATETIME` | YES | — |  | No | — | `completed_at` field stored on `student_setup_checklists`. |
| `is_dismissed` | `INTEGER` | YES | `0` |  | No | — | `is_dismissed` field stored on `student_setup_checklists`. |
| `dismissed_at` | `DATETIME` | YES | — |  | No | — | `dismissed_at` field stored on `student_setup_checklists`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |

## student_streaks

Stores `student_streaks` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `student_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `current_streak` | `INTEGER` | NO | `0` |  | No | — | `current_streak` field stored on `student_streaks`. |
| `longest_streak` | `INTEGER` | NO | `0` |  | No | — | `longest_streak` field stored on `student_streaks`. |
| `last_activity_date` | `TEXT` | YES | — |  | No | — | `last_activity_date` field stored on `student_streaks`. |
| `total_active_days` | `INTEGER` | NO | `0` |  | No | — | `total_active_days` field stored on `student_streaks`. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## student_timezone_settings

Stores `student_timezone_settings` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `timezone_id` | `TEXT` | NO | `'UTC'` |  | No | — | `timezone_id` field stored on `student_timezone_settings`. |
| `auto_detect` | `BOOLEAN` | NO | `1` |  | No | — | `auto_detect` field stored on `student_timezone_settings`. |
| `last_updated` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `last_updated` field stored on `student_timezone_settings`. |

## student_weak_topic_statuses

Stores `student_weak_topic_statuses` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `student_weak_topic_statuses`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic_key` | `TEXT` | NO | — |  | No | — | `topic_key` field stored on `student_weak_topic_statuses`. |
| `status` | `TEXT` | NO | `'active'` |  | No | — | `status` field stored on `student_weak_topic_statuses`. |
| `notes` | `TEXT` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## study_sessions

Stores `study_sessions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `study_sessions`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `topic` | `TEXT` | NO | — |  | No | — | `topic` field stored on `study_sessions`. |
| `start_time` | `TIMESTAMP` | NO | — |  | No | — | `start_time` field stored on `study_sessions`. |
| `end_time` | `TIMESTAMP` | YES | — |  | No | — | `end_time` field stored on `study_sessions`. |
| `duration_seconds` | `INTEGER` | YES | `0` |  | No | — | `duration_seconds` field stored on `study_sessions`. |
| `status` | `TEXT` | NO | `'IN_PROGRESS'` |  | No | — | `status` field stored on `study_sessions`. |
| `is_manual` | `INTEGER` | NO | `0` |  | No | — | `is_manual` field stored on `study_sessions`. |
| `is_capped` | `INTEGER` | NO | `0` |  | No | — | `is_capped` field stored on `study_sessions`. |
| `capped_reason` | `TEXT` | YES | — |  | No | — | `capped_reason` field stored on `study_sessions`. |
| `goal_id` | `INTEGER` | YES | — |  | No | — | `goal_id` field stored on `study_sessions`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## subject_confidence_history

Stores `subject_confidence_history` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `subject_confidence_history`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `subject_key` | `TEXT` | NO | — |  | No | — | `subject_key` field stored on `subject_confidence_history`. |
| `confidence_score` | `INTEGER` | NO | — |  | No | — | `confidence_score` field stored on `subject_confidence_history`. |
| `recorded_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `recorded_at` field stored on `subject_confidence_history`. |

## subject_confidence_ratings

Stores `subject_confidence_ratings` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `subject_confidence_ratings`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `subject_key` | `TEXT` | NO | — |  | No | — | `subject_key` field stored on `subject_confidence_ratings`. |
| `subject_name` | `TEXT` | NO | — |  | No | — | `subject_name` field stored on `subject_confidence_ratings`. |
| `confidence_score` | `INTEGER` | NO | — |  | No | — | `confidence_score` field stored on `subject_confidence_ratings`. |
| `notes` | `TEXT` | YES | `''` |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## subject_interview_sessions

Stores `subject_interview_sessions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `session_id` | `TEXT` | YES | — | YES | No | — | Primary key for `subject_interview_sessions`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `subject_slug` | `TEXT` | NO | — |  | No | — | `subject_slug` field stored on `subject_interview_sessions`. |
| `subject_name` | `TEXT` | NO | — |  | No | — | `subject_name` field stored on `subject_interview_sessions`. |
| `question_text` | `TEXT` | NO | — |  | No | — | `question_text` field stored on `subject_interview_sessions`. |
| `student_answer` | `TEXT` | YES | — |  | No | — | `student_answer` field stored on `subject_interview_sessions`. |
| `evaluation_json` | `TEXT` | YES | — |  | No | — | `evaluation_json` field stored on `subject_interview_sessions`. |
| `overall_score` | `INTEGER` | YES | `0` |  | No | — | `overall_score` field stored on `subject_interview_sessions`. |
| `completed` | `INTEGER` | YES | `0` |  | No | — | `completed` field stored on `subject_interview_sessions`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## system_status_incidents

Stores `system_status_incidents` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `system_status_incidents`. |
| `title` | `TEXT` | NO | — |  | No | — | `title` field stored on `system_status_incidents`. |
| `subsystem` | `TEXT` | NO | — |  | No | — | `subsystem` field stored on `system_status_incidents`. |
| `severity` | `TEXT` | NO | `'maintenance'` |  | No | — | `severity` field stored on `system_status_incidents`. |
| `message` | `TEXT` | NO | — |  | No | — | `message` field stored on `system_status_incidents`. |
| `scheduled_start` | `TIMESTAMP` | YES | — |  | No | — | `scheduled_start` field stored on `system_status_incidents`. |
| `scheduled_end` | `TIMESTAMP` | YES | — |  | No | — | `scheduled_end` field stored on `system_status_incidents`. |
| `is_active` | `INTEGER` | YES | `1` |  | No | — | `is_active` field stored on `system_status_incidents`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## technical_self_assessments

Stores `technical_self_assessments` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `technical_self_assessments`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `skill_name` | `TEXT` | NO | — |  | No | — | `skill_name` field stored on `technical_self_assessments`. |
| `category` | `TEXT` | NO | — |  | No | — | `category` field stored on `technical_self_assessments`. |
| `proficiency_level` | `TEXT` | NO | — |  | No | — | `proficiency_level` field stored on `technical_self_assessments`. |
| `years_experience` | `REAL` | YES | `0` |  | No | — | `years_experience` field stored on `technical_self_assessments`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## terms_acceptances

Audit log of Terms of Service versions and timestamps accepted by each user.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `terms_acceptances`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `terms_version` | `TEXT` | NO | — |  | No | — | `terms_version` field stored on `terms_acceptances`. |
| `accepted_at` | `TIMESTAMP` | NO | — |  | No | — | `accepted_at` field stored on `terms_acceptances`. |
| `source` | `TEXT` | NO | `'registration'` |  | No | — | `source` field stored on `terms_acceptances`. |

## unsuitable_question_flags

Stores `unsuitable_question_flags` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `unsuitable_question_flags`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `session_id` | `TEXT` | NO | — |  | No | — | `session_id` field stored on `unsuitable_question_flags`. |
| `question_index` | `INTEGER` | NO | — |  | No | — | `question_index` field stored on `unsuitable_question_flags`. |
| `question_hash` | `TEXT` | NO | — |  | No | — | `question_hash` field stored on `unsuitable_question_flags`. |
| `question_text` | `TEXT` | NO | — |  | No | — | `question_text` field stored on `unsuitable_question_flags`. |
| `reason` | `TEXT` | NO | — |  | No | — | `reason` field stored on `unsuitable_question_flags`. |
| `comment` | `TEXT` | YES | — |  | No | — | `comment` field stored on `unsuitable_question_flags`. |
| `status` | `TEXT` | YES | `'Pending'` |  | No | — | `status` field stored on `unsuitable_question_flags`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## user_ai_quota_overrides

Stores `user_ai_quota_overrides` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `user_ai_quota_overrides`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `operation` | `TEXT` | NO | — |  | No | — | `operation` field stored on `user_ai_quota_overrides`. |
| `custom_limit` | `INTEGER` | NO | — |  | No | — | `custom_limit` field stored on `user_ai_quota_overrides`. |
| `created_by` | `TEXT` | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## user_company_watchlist

Stores `user_company_watchlist` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `user_company_watchlist`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `company_id` | `TEXT` | NO | — |  | No | — | `company_id` field stored on `user_company_watchlist`. |
| `company_name` | `TEXT` | NO | — |  | No | — | `company_name` field stored on `user_company_watchlist`. |
| `followed_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `followed_at` field stored on `user_company_watchlist`. |
| `last_viewed_at` | `TIMESTAMP` | YES | — |  | No | — | `last_viewed_at` field stored on `user_company_watchlist`. |
| `notes` | `TEXT` | YES | — |  | **Yes** (Resume & Career Content) | [Per-Analysis or Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |

## user_feedback

Stores `user_feedback` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `user_feedback`. |
| `student_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `rating` | `INTEGER` | NO | — |  | No | — | `rating` field stored on `user_feedback`. |
| `category` | `TEXT` | NO | — |  | No | — | `category` field stored on `user_feedback`. |
| `comment` | `TEXT` | NO | — |  | No | — | `comment` field stored on `user_feedback`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## user_notification_states

Stores `user_notification_states` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `user_notification_states`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `notification_id` | `TEXT` | NO | — |  | No | — | `notification_id` field stored on `user_notification_states`. |
| `is_read` | `INTEGER` | YES | `0` |  | No | — | `is_read` field stored on `user_notification_states`. |
| `is_dismissed` | `INTEGER` | YES | `0` |  | No | — | `is_dismissed` field stored on `user_notification_states`. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## users

Registered student and administrator accounts, authentication credentials, 2FA secrets, and Terms acceptance metadata.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Unique internal account identifier. |
| `name` | `TEXT` | NO | — |  | **Yes** (Identity) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Display name entered by the user at registration. |
| `email` | `TEXT` | NO | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Verified college or personal email address used for login and alerts. |
| `password_hash` | `TEXT` | NO | — |  | **Yes** (Credentials) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Salted cryptographic password hash (never plaintext). |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `leaderboard_opt_in` | `INTEGER` | NO | `1` |  | No | — | `leaderboard_opt_in` field stored on `users`. |
| `is_verified` | `INTEGER` | YES | `0` |  | No | — | `is_verified` field stored on `users`. |
| `verification_token` | `TEXT` | YES | — |  | **Yes** (Auth / Verification Token) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Single-use or session authentication token. |
| `token_created_at` | `TIMESTAMP` | YES | — |  | No | — | `token_created_at` field stored on `users`. |
| `two_factor_enabled` | `INTEGER` | NO | `0` |  | No | — | `two_factor_enabled` field stored on `users`. |
| `two_factor_secret` | `TEXT` | YES | — |  | **Yes** (Credentials) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Shared TOTP authenticator secret for 2FA verification. |
| `two_factor_backup_codes` | `TEXT` | YES | — |  | **Yes** (Credentials) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Hashed backup recovery codes JSON. |
| `terms_version_accepted` | `TEXT` | YES | — |  | No | — | `terms_version_accepted` field stored on `users`. |
| `terms_accepted_at` | `TIMESTAMP` | YES | — |  | No | — | `terms_accepted_at` field stored on `users`. |
| `is_active` | `INTEGER` | NO | `1` |  | No | — | `is_active` field stored on `users`. |
| `google_sub` | `TEXT` | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Google OAuth subject identifier linked after verified email sign-in. |

## vocabulary_submissions

Stores `vocabulary_submissions` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `TEXT` | YES | — | YES | No | — | Primary key for `vocabulary_submissions`. |
| `kind` | `TEXT` | NO | — |  | No | — | `kind` field stored on `vocabulary_submissions`. |
| `raw_value` | `TEXT` | NO | — |  | No | — | `raw_value` field stored on `vocabulary_submissions`. |
| `submitted_by` | `TEXT` | YES | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `status` | `TEXT` | NO | `'pending'` |  | No | — | `status` field stored on `vocabulary_submissions`. |
| `mapped_canonical` | `TEXT` | YES | — |  | No | — | `mapped_canonical` field stored on `vocabulary_submissions`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `reviewed_at` | `TIMESTAMP` | YES | — |  | No | — | `reviewed_at` field stored on `vocabulary_submissions`. |
| `reviewed_by` | `TEXT` | YES | — |  | No | — | `reviewed_by` field stored on `vocabulary_submissions`. |

## voice_interview_submissions

Recorded audio paths, transcripts, and speech analytics from voice interview practice.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `voice_interview_submissions`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Configurable Media/Draft Retention + Account Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `session_id` | `TEXT` | NO | — |  | No | — | `session_id` field stored on `voice_interview_submissions`. |
| `question_id` | `TEXT` | NO | — |  | No | — | `question_id` field stored on `voice_interview_submissions`. |
| `question_text` | `TEXT` | NO | — |  | No | — | `question_text` field stored on `voice_interview_submissions`. |
| `duration_seconds` | `REAL` | YES | `0.0` |  | No | — | `duration_seconds` field stored on `voice_interview_submissions`. |
| `audio_format` | `TEXT` | YES | `'webm'` |  | No | — | `audio_format` field stored on `voice_interview_submissions`. |
| `raw_transcript` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Configurable Media/Draft Retention + Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `edited_transcript` | `TEXT` | NO | — |  | **Yes** (Resume & Career Content) | [Configurable Media/Draft Retention + Account Delete](#personal-data-retention--deletion-paths) | Candidate-authored resume, code, story, or interview content. |
| `words_per_minute` | `REAL` | YES | `0.0` |  | No | — | `words_per_minute` field stored on `voice_interview_submissions`. |
| `filler_words_detected` | `TEXT` | YES | `'[]'` |  | No | — | `filler_words_detected` field stored on `voice_interview_submissions`. |
| `confidence_score` | `REAL` | YES | `1.0` |  | No | — | `confidence_score` field stored on `voice_interview_submissions`. |
| `status` | `TEXT` | YES | `'transcribed'` |  | No | — | `status` field stored on `voice_interview_submissions`. |
| `created_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## weekly_email_preferences

Stores `weekly_email_preferences` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `is_enabled` | `INTEGER` | YES | `1` |  | No | — | `is_enabled` field stored on `weekly_email_preferences`. |
| `recipient_email` | `TEXT` | YES | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `updated_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | UTC timestamp recording when the row was created or updated. |

## weekly_prep_goals

Stores `weekly_prep_goals` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `user_id` | `TEXT` | YES | — | YES | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `goals_json` | `TEXT` | NO | — |  | No | — | `goals_json` field stored on `weekly_prep_goals`. |
| `updated_at` | `TEXT` | NO | — |  | No | — | UTC timestamp recording when the row was created or updated. |

## weekly_summary_logs

Stores `weekly_summary_logs` records.

| Column | Type | Nullable | Default | PK | Personal Data | Retention / Deletion | Description |
|---|---|:---:|---|:---:|:---:|---|---|
| `id` | `INTEGER` | YES | — | YES | No | — | Primary key for `weekly_summary_logs`. |
| `user_id` | `TEXT` | NO | — |  | **Yes** (Account Identifier) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Identifier linking record to a user account. |
| `recipient_email` | `TEXT` | NO | — |  | **Yes** (Contact Info) | [Account & Cascading Delete](#personal-data-retention--deletion-paths) | Email address used for identification or notifications. |
| `week_label` | `TEXT` | NO | — |  | No | — | `week_label` field stored on `weekly_summary_logs`. |
| `problems_solved_count` | `INTEGER` | YES | `0` |  | No | — | `problems_solved_count` field stored on `weekly_summary_logs`. |
| `interviews_count` | `INTEGER` | YES | `0` |  | No | — | `interviews_count` field stored on `weekly_summary_logs`. |
| `avg_score` | `REAL` | YES | `0.0` |  | No | — | `avg_score` field stored on `weekly_summary_logs`. |
| `upcoming_deadlines_count` | `INTEGER` | YES | `0` |  | No | — | `upcoming_deadlines_count` field stored on `weekly_summary_logs`. |
| `sent_status` | `TEXT` | YES | `'sent'` |  | No | — | `sent_status` field stored on `weekly_summary_logs`. |
| `sent_at` | `TIMESTAMP` | YES | `CURRENT_TIMESTAMP` |  | No | — | `sent_at` field stored on `weekly_summary_logs`. |
