-- Legacy Schema Snapshot: v008_mid_release (migrations 001 through 008 applied)
-- Represents an existing database before migrations 009..021 (student_profiles.college,
-- student_profiles.backlogs, bookmarked_interview_questions score tracking, ToS fields, and grade scales).

BEGIN TRANSACTION;
CREATE TABLE ai_call_metrics (
            id TEXT PRIMARY KEY,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            feature TEXT NOT NULL DEFAULT 'analysis',
            model TEXT NOT NULL,
            latency_ms REAL NOT NULL DEFAULT 0.0,
            token_count INTEGER DEFAULT 0,
            prompt_tokens INTEGER DEFAULT 0,
            candidate_tokens INTEGER DEFAULT 0,
            success INTEGER NOT NULL DEFAULT 1,
            error_type TEXT
        );
CREATE TABLE analyses (
            id TEXT PRIMARY KEY,
            resume_filename TEXT NOT NULL,
            company_name TEXT NOT NULL,
            job_description TEXT,
            results_json TEXT NOT NULL,
            student_id TEXT DEFAULT 'default_student',
            version_number INTEGER DEFAULT 1,
            target_role TEXT DEFAULT 'Software Engineer',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE analysis_annotations (
            id TEXT PRIMARY KEY,
            analysis_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            annotation_type TEXT NOT NULL DEFAULT 'note',
            section TEXT NOT NULL DEFAULT 'General',
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CHECK(annotation_type IN ('note', 'highlight'))
        );
CREATE TABLE analysis_cache (
            input_hash TEXT NOT NULL,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            analysis_id TEXT NOT NULL,
            created_at REAL NOT NULL,
            expires_at REAL NOT NULL,
            PRIMARY KEY (input_hash, student_id),
            FOREIGN KEY (analysis_id) REFERENCES analyses (id) ON DELETE CASCADE
        );
CREATE TABLE analysis_section_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            analysis_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            section TEXT NOT NULL,
            rating TEXT NOT NULL,
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(analysis_id, user_id, section)
        );
CREATE TABLE aptitude_attempts (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            test_category TEXT NOT NULL,
            total_questions INTEGER NOT NULL,
            correct_count INTEGER NOT NULL,
            score_percentage REAL NOT NULL,
            time_taken_seconds INTEGER NOT NULL,
            time_limit_seconds INTEGER NOT NULL,
            timed_out INTEGER NOT NULL DEFAULT 0,
            topic_accuracy_json TEXT NOT NULL,
            weak_topics_json TEXT NOT NULL,
            results_json TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE auth_sessions (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            client_label TEXT NOT NULL DEFAULT 'Web browser',
            created_at REAL NOT NULL,
            last_seen_at REAL NOT NULL,
            revoked_at REAL
        );
CREATE TABLE batch_comparisons (
            id TEXT PRIMARY KEY,
            student_id TEXT DEFAULT 'default_student',
            resume_filename TEXT NOT NULL,
            companies_json TEXT NOT NULL,
            results_json TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE bookmarked_coding_questions (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            problem_id TEXT NOT NULL,
            problem_data TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, problem_id)
        );
CREATE TABLE bookmarked_interview_questions (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            question_id TEXT NOT NULL,
            question_text TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Technical',
            company_name TEXT NOT NULL DEFAULT 'General',
            notes TEXT DEFAULT '',
            metadata_json TEXT DEFAULT '{}',
            is_practiced INTEGER NOT NULL DEFAULT 0,
            last_practiced_at TIMESTAMP,
            practice_answer TEXT DEFAULT '',
            practice_evaluation_json TEXT DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, question_id)
        );
CREATE TABLE career_preferences (
            student_id TEXT PRIMARY KEY,
            target_roles TEXT,
            target_companies TEXT,
            preferred_locations TEXT,
            preferred_work_modes TEXT,
            preferred_role_types TEXT,
            expected_salary_min REAL DEFAULT 0,
            preferred_industries TEXT,
            primary_skills TEXT,
            notes TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE coding_submissions (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            analysis_id TEXT,
            question_title TEXT NOT NULL,
            company_name TEXT NOT NULL DEFAULT 'General',
            language TEXT NOT NULL DEFAULT 'python',
            code TEXT NOT NULL,
            passed INTEGER NOT NULL DEFAULT 0,
            score INTEGER NOT NULL DEFAULT 0,
            tests_passed INTEGER NOT NULL DEFAULT 0,
            total_tests INTEGER NOT NULL DEFAULT 0,
            test_results_json TEXT,
            complexity_analysis TEXT,
            feedback TEXT,
            submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE cohort_benchmarks (
            id TEXT PRIMARY KEY,
            analysis_id TEXT,
            student_handle TEXT NOT NULL,
            department TEXT NOT NULL DEFAULT 'Computer Science',
            grad_year INTEGER NOT NULL DEFAULT 2026,
            ats_score INTEGER NOT NULL DEFAULT 70,
            job_match_score INTEGER NOT NULL DEFAULT 65,
            overall_score REAL NOT NULL DEFAULT 67.5,
            target_company TEXT NOT NULL DEFAULT 'General',
            skills_count INTEGER NOT NULL DEFAULT 0,
            tier TEXT NOT NULL DEFAULT 'Silver',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE company_preparation_checklists (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            company_name TEXT NOT NULL,
            checklist_json TEXT NOT NULL,
            completion_percentage REAL NOT NULL DEFAULT 0.0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE email_notification_preferences (
            student_id TEXT PRIMARY KEY,
            email TEXT,
            output_language TEXT NOT NULL DEFAULT 'en',
            email_enabled INTEGER NOT NULL DEFAULT 1,
            notify_welcome INTEGER NOT NULL DEFAULT 1,
            notify_application_created INTEGER NOT NULL DEFAULT 1,
            notify_status_change INTEGER NOT NULL DEFAULT 1,
            notify_interview_reminder INTEGER NOT NULL DEFAULT 1,
            notify_deadline_reminder INTEGER NOT NULL DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE email_verification_tokens (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at INTEGER NOT NULL,
            used_at INTEGER DEFAULT NULL,
            created_at INTEGER NOT NULL
        );
CREATE TABLE gd_practice_attempts (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            topic_id TEXT,
            topic_title TEXT NOT NULL,
            category TEXT NOT NULL,
            contribution_type TEXT NOT NULL,
            contribution_text TEXT NOT NULL,
            word_count INTEGER DEFAULT 0,
            overall_score INTEGER DEFAULT 0,
            content_score INTEGER DEFAULT 0,
            structure_score INTEGER DEFAULT 0,
            balance_score INTEGER DEFAULT 0,
            clarity_score INTEGER DEFAULT 0,
            stronger_opening TEXT,
            missed_counterpoint TEXT,
            feedback_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE gemini_api_logs (
            id TEXT PRIMARY KEY,
            endpoint TEXT NOT NULL,
            model_name TEXT NOT NULL,
            prompt_tokens INTEGER DEFAULT 0,
            candidate_tokens INTEGER DEFAULT 0,
            total_tokens INTEGER DEFAULT 0,
            estimated_cost_usd REAL DEFAULT 0.0,
            latency_ms INTEGER DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'success',
            error_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE interview_experience_helpful_votes (
            id TEXT PRIMARY KEY,
            experience_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(experience_id, student_id)
        );
CREATE TABLE interview_experiences (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            candidate_name TEXT NOT NULL DEFAULT 'Anonymous Candidate',
            company_name TEXT NOT NULL,
            role_title TEXT NOT NULL,
            interview_date TEXT NOT NULL,
            rounds_json TEXT NOT NULL,
            overall_verdict TEXT NOT NULL DEFAULT 'Offer',
            difficulty_level TEXT NOT NULL DEFAULT 'Medium',
            tips_and_preparation TEXT,
            helpful_count INTEGER NOT NULL DEFAULT 0,
            reported_flag INTEGER NOT NULL DEFAULT 0,
            report_reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE interview_preparation_notes (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Technical',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE interviews (
            id TEXT PRIMARY KEY,
            analysis_id TEXT NOT NULL,
            current_question_index INTEGER NOT NULL DEFAULT 0,
            questions_json TEXT NOT NULL,
            answers_json TEXT NOT NULL,
            completed INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (analysis_id) REFERENCES analyses (id) ON DELETE CASCADE
        );
CREATE TABLE job_application_contacts (
            id TEXT PRIMARY KEY,
            application_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            name TEXT NOT NULL,
            role TEXT,
            email TEXT,
            phone TEXT,
            linkedin_url TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (application_id) REFERENCES job_applications(id) ON DELETE CASCADE
        );
CREATE TABLE job_applications (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            company_name TEXT NOT NULL,
            role_title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Applied',
            application_date TEXT NOT NULL,
            job_url TEXT,
            job_description TEXT,
            notes TEXT,
            location TEXT DEFAULT 'Remote',
            job_type TEXT DEFAULT 'Full-Time',
            experience_level TEXT DEFAULT 'Entry-Level',
            deadline_date TEXT,
            resume_analysis_id TEXT,
            resume_filename TEXT,
            resume_version INTEGER,
            job_description_snapshot TEXT,
            tags TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE password_reset_tokens (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at INTEGER NOT NULL,
            used_at INTEGER DEFAULT NULL,
            created_at INTEGER NOT NULL
        );
CREATE TABLE preparation_activity_log (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            activity_date TEXT NOT NULL,
            activity_type TEXT NOT NULL,
            metadata_json TEXT DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, activity_date, activity_type)
        );
CREATE TABLE preparation_calendar_events (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            title TEXT NOT NULL,
            event_type TEXT NOT NULL DEFAULT 'preparation',
            event_date TEXT NOT NULL,
            event_time TEXT,
            company_name TEXT,
            description TEXT,
            priority TEXT NOT NULL DEFAULT 'Medium',
            completed INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE recently_viewed_jobs (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            job_id TEXT NOT NULL,
            job_title TEXT DEFAULT '',
            company TEXT DEFAULT '',
            company_name TEXT DEFAULT '',
            role_title TEXT DEFAULT '',
            location TEXT,
            salary TEXT,
            salary_range TEXT,
            apply_url TEXT,
            experience_level TEXT,
            match_score INTEGER DEFAULT 0,
            source_url TEXT,
            viewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, job_id)
        );
CREATE TABLE saved_job_descriptions (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            company_name TEXT NOT NULL,
            role_title TEXT NOT NULL,
            source TEXT NOT NULL,
            description TEXT NOT NULL,
            notes TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            description TEXT
        );
INSERT INTO "schema_migrations" VALUES('001_core_schema','2026-12-02 16:06:53','Create analyses, interviews, users, job applications, cohort benchmarks');
INSERT INTO "schema_migrations" VALUES('002_user_auth_and_sessions','2026-12-02 16:06:53','Create auth_sessions, notification preferences, feedback, assessments');
INSERT INTO "schema_migrations" VALUES('003_tracker_and_events','2026-12-02 16:06:53','Create prep calendar, checklists, contacts; ensure deadline_date column');
INSERT INTO "schema_migrations" VALUES('004_coding_practice_and_interviews','2026-12-02 16:06:53','Create coding submissions, profiles, bookmarks, experiences, prep notes');
INSERT INTO "schema_migrations" VALUES('005_annotations_and_saved_jds','2026-12-02 16:06:53','Create analysis annotations, saved job descriptions, viewed jobs');
INSERT INTO "schema_migrations" VALUES('006_tokens_and_streaks','2026-12-02 16:06:53','Create email/password reset tokens, activity log, student streaks, feedback');
INSERT INTO "schema_migrations" VALUES('007_monitoring_and_practice','2026-12-02 16:06:53','Create analysis cache, aptitude, gd attempts, gemini logs, telemetry');
INSERT INTO "schema_migrations" VALUES('008_reports_and_sharing','2026-12-02 16:06:53','Create shared reports and view logs for mentor reviews');
CREATE TABLE secure_shared_reports (
            id TEXT PRIMARY KEY,
            token TEXT UNIQUE NOT NULL,
            analysis_id TEXT NOT NULL,
            student_id TEXT NOT NULL,
            is_active INTEGER DEFAULT 1,
            view_count INTEGER DEFAULT 0,
            expires_at TIMESTAMP NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            revoked_at TIMESTAMP,
            last_viewed_at TIMESTAMP,
            FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
        );
CREATE TABLE shared_report_views (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            share_id TEXT NOT NULL,
            viewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            viewer_ip TEXT,
            user_agent TEXT,
            FOREIGN KEY (share_id) REFERENCES shared_reports(id) ON DELETE CASCADE
        );
CREATE TABLE shared_reports (
            id TEXT PRIMARY KEY,
            analysis_id TEXT NOT NULL,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            access_code TEXT,
            FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
        );
CREATE TABLE student_profiles (
            student_id TEXT PRIMARY KEY,
            full_name TEXT,
            email TEXT,
            phone TEXT,
            department TEXT,
            grad_year INTEGER,
            cgpa REAL,
            target_role TEXT,
            target_company TEXT,
            skills_json TEXT,
            linkedin_url TEXT,
            github_url TEXT,
            has_resume_uploaded INTEGER DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE student_streaks (
            student_id TEXT PRIMARY KEY,
            current_streak INTEGER NOT NULL DEFAULT 0,
            longest_streak INTEGER NOT NULL DEFAULT 0,
            last_activity_date TEXT,
            total_active_days INTEGER NOT NULL DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE technical_self_assessments (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            skill_name TEXT NOT NULL,
            category TEXT NOT NULL,
            proficiency_level TEXT NOT NULL,
            years_experience REAL DEFAULT 0,
            notes TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, skill_name)
        );
CREATE TABLE user_feedback (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
            category TEXT NOT NULL,
            comment TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
CREATE TABLE users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            leaderboard_opt_in INTEGER NOT NULL DEFAULT 1,
            is_verified INTEGER DEFAULT 0,
            verification_token TEXT,
            token_created_at TIMESTAMP,
            two_factor_enabled INTEGER NOT NULL DEFAULT 0,
            two_factor_secret TEXT,
            two_factor_backup_codes TEXT
        );
CREATE INDEX idx_analyses_created_at ON analyses (created_at DESC);
CREATE INDEX idx_analyses_student_version ON analyses (student_id, version_number ASC);
CREATE INDEX idx_analyses_student_created ON analyses (student_id, created_at DESC);
CREATE INDEX idx_analyses_student_company ON analyses (student_id, company_name, created_at DESC);
CREATE INDEX idx_interviews_analysis_id ON interviews (analysis_id);
CREATE INDEX idx_interviews_analysis_completed ON interviews (analysis_id, completed);
CREATE INDEX idx_batch_comparisons_created ON batch_comparisons (created_at DESC);
CREATE INDEX idx_job_applications_student ON job_applications (student_id, created_at DESC);
CREATE INDEX idx_job_apps_student_status ON job_applications (student_id, status);
CREATE INDEX idx_job_apps_student_appdate ON job_applications (student_id, application_date DESC, created_at DESC);
CREATE INDEX idx_job_apps_company ON job_applications (student_id, company_name);
CREATE INDEX idx_job_apps_resume_analysis ON job_applications (resume_analysis_id);
CREATE INDEX idx_cohort_overall ON cohort_benchmarks (overall_score DESC);
CREATE INDEX idx_cohort_dept_year ON cohort_benchmarks (department, grad_year);
CREATE INDEX idx_cohort_analysis_id ON cohort_benchmarks (analysis_id);
CREATE INDEX idx_cohort_dept_score ON cohort_benchmarks (department, overall_score DESC);
CREATE INDEX idx_users_created_at ON users (created_at DESC);
CREATE INDEX idx_users_email ON users (email);
CREATE INDEX idx_auth_sessions_user ON auth_sessions (user_id, last_seen_at);
CREATE INDEX idx_auth_sessions_active ON auth_sessions (user_id, revoked_at, last_seen_at DESC);
CREATE INDEX idx_user_feedback_student ON user_feedback (student_id, created_at DESC);
CREATE INDEX idx_tech_assessments_student ON technical_self_assessments (student_id, category);
CREATE INDEX idx_calendar_student_date ON preparation_calendar_events (student_id, event_date ASC);
CREATE INDEX idx_calendar_student_completed ON preparation_calendar_events (student_id, completed, event_date ASC);
CREATE UNIQUE INDEX idx_checklist_student_comp ON company_preparation_checklists (student_id, company_name);
CREATE INDEX idx_job_app_contacts_app ON job_application_contacts (application_id, student_id);
CREATE INDEX idx_coding_subs_student ON coding_submissions (student_id, submitted_at DESC);
CREATE INDEX idx_coding_subs_analysis ON coding_submissions (analysis_id);
CREATE INDEX idx_interview_bookmarks_student ON bookmarked_interview_questions (student_id, category, created_at DESC);
CREATE INDEX idx_interview_bookmarks_practiced ON bookmarked_interview_questions (student_id, is_practiced, created_at DESC);
CREATE INDEX idx_experiences_company ON interview_experiences (company_name, interview_date DESC);
CREATE INDEX idx_experiences_reported_date ON interview_experiences (reported_flag, interview_date DESC, created_at DESC);
CREATE INDEX idx_experiences_student ON interview_experiences (student_id, created_at DESC);
CREATE INDEX idx_experiences_helpful ON interview_experiences (helpful_count DESC, interview_date DESC);
CREATE INDEX idx_helpful_votes_exp ON interview_experience_helpful_votes (experience_id);
CREATE INDEX idx_helpful_votes_student ON interview_experience_helpful_votes (student_id);
CREATE INDEX idx_prep_notes_student_created ON interview_preparation_notes (student_id, created_at DESC);
CREATE INDEX idx_prep_notes_student_category ON interview_preparation_notes (student_id, category);
CREATE INDEX idx_prep_notes_student_updated ON interview_preparation_notes (student_id, updated_at DESC, created_at DESC);
CREATE INDEX idx_analysis_annotations_owner ON analysis_annotations (student_id, analysis_id, updated_at DESC);
CREATE INDEX idx_saved_jd_student_updated ON saved_job_descriptions (student_id, updated_at DESC);
CREATE INDEX idx_saved_jd_student_company ON saved_job_descriptions (student_id, company_name);
CREATE INDEX idx_viewed_jobs_student ON recently_viewed_jobs (student_id, viewed_at DESC);
CREATE INDEX idx_email_verif_tokens ON email_verification_tokens (token_hash);
CREATE INDEX idx_pwd_reset_tokens ON password_reset_tokens (token_hash);
CREATE INDEX idx_prep_act_student_date ON preparation_activity_log (student_id, activity_date);
CREATE INDEX idx_prep_act_student_date_desc ON preparation_activity_log (student_id, activity_date DESC, created_at DESC);
CREATE INDEX idx_prep_act_student_created ON preparation_activity_log (student_id, created_at DESC);
CREATE INDEX idx_prep_act_activity_type ON preparation_activity_log (student_id, activity_type);
CREATE INDEX idx_section_feedback_analysis ON analysis_section_feedback (analysis_id);
CREATE INDEX idx_section_feedback_section ON analysis_section_feedback (section);
CREATE INDEX idx_analysis_cache_hash ON analysis_cache(input_hash);
CREATE INDEX idx_analysis_cache_expires ON analysis_cache(expires_at);
CREATE INDEX idx_aptitude_student ON aptitude_attempts (student_id, created_at DESC);
CREATE INDEX idx_gd_attempts_student ON gd_practice_attempts (student_id, created_at DESC);
CREATE INDEX idx_gemini_api_logs_created ON gemini_api_logs (created_at DESC);
CREATE INDEX idx_gemini_api_logs_status ON gemini_api_logs (status);
CREATE INDEX idx_ai_metrics_timestamp ON ai_call_metrics (timestamp DESC);
CREATE INDEX idx_ai_metrics_feature ON ai_call_metrics (feature);
CREATE INDEX idx_shared_reports_analysis ON shared_reports (analysis_id, is_active);
CREATE INDEX idx_shared_reports_student ON shared_reports (student_id, created_at DESC);
CREATE INDEX idx_shared_report_views_share ON shared_report_views (share_id, viewed_at DESC);
CREATE INDEX idx_secure_shared_reports_token ON secure_shared_reports (token);
CREATE INDEX idx_secure_shared_reports_student ON secure_shared_reports (student_id, created_at DESC);

INSERT INTO users (id, name, email, password_hash, leaderboard_opt_in, is_verified, two_factor_enabled)
VALUES
    ('usr_v8_001', 'Ananya Rao', 'ananya.rao@campus.edu', 'pbkdf2:sha256:v8sample1', 1, 1, 0),
    ('usr_v8_002', 'Rohan Mehta', 'rohan.mehta@campus.edu', 'pbkdf2:sha256:v8sample2', 0, 1, 1);

INSERT INTO analyses (id, resume_filename, company_name, job_description, results_json, student_id, version_number, target_role)
VALUES
    ('ana_v8_001', 'ananya_resume_v2.pdf', 'Google', 'Software Engineer University Grad', '{"ats_score": 84, "match_percentage": 79}', 'usr_v8_001', 2, 'Software Engineer'),
    ('ana_v8_002', 'rohan_cv.pdf', 'Amazon', 'SDE-1 Backend', '{"ats_score": 76, "match_percentage": 72}', 'usr_v8_002', 1, 'Backend Engineer');

INSERT INTO student_profiles (student_id, full_name, email, phone, department, grad_year, cgpa, target_role, target_company, skills_json, has_resume_uploaded)
VALUES
    ('usr_v8_001', 'Ananya Rao', 'ananya.rao@campus.edu', '9876543210', 'Computer Science', 2026, 8.92, 'Software Engineer', 'Google', '["Python", "SQL", "Flask"]', 1);

INSERT INTO job_applications (id, student_id, company_name, role_title, status, application_date, location, job_type, experience_level, resume_analysis_id, tags)
VALUES
    ('app_v8_001', 'usr_v8_001', 'Google', 'SWE Intern', 'Interview', '2026-01-15', 'Bengaluru', 'Internship', 'Entry-Level', 'ana_v8_001', 'dream,priority');

INSERT INTO bookmarked_interview_questions (id, student_id, question_id, question_text, category, company_name, is_practiced)
VALUES
    ('bmq_v8_001', 'usr_v8_001', 'q-lru-cache', 'Design an O(1) LRU Cache.', 'Data Structures', 'Google', 1);

INSERT INTO auth_sessions (id, user_id, token_hash, client_label, created_at, last_seen_at)
VALUES
    ('ses_v8_001', 'usr_v8_001', 'sha256-session-v8-token', 'Firefox Linux', 1735689600.0, 1735693200.0);

INSERT INTO shared_reports (id, analysis_id, student_id, expires_at, is_active)
VALUES
    ('shr_v8_001', 'ana_v8_001', 'usr_v8_001', '2027-01-01 00:00:00', 1);

INSERT INTO cohort_benchmarks (id, analysis_id, student_handle, department, grad_year, ats_score, job_match_score, overall_score, target_company, skills_count, tier)
VALUES
    ('coh_v8_001', 'ana_v8_001', 'ananya_r', 'Computer Science', 2026, 84, 79, 81.5, 'Google', 12, 'Gold');

COMMIT;
