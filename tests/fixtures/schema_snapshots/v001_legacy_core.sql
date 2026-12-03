-- Legacy Schema Snapshot: v001_legacy_core (migration 001_core_schema only)
-- Represents an early v1 installation before migrations 002..021, where
-- job_applications lacked tracker metadata columns (added in 003) and users
-- lacked terms_version_accepted / terms_accepted_at (added in 020).

BEGIN TRANSACTION;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    description TEXT
);

INSERT INTO schema_migrations (version, description)
VALUES ('001_core_schema', 'Create analyses, interviews, users, job applications, cohort benchmarks');

CREATE TABLE IF NOT EXISTS analyses (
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

CREATE TABLE IF NOT EXISTS interviews (
    id TEXT PRIMARY KEY,
    analysis_id TEXT NOT NULL,
    current_question_index INTEGER NOT NULL DEFAULT 0,
    questions_json TEXT NOT NULL,
    answers_json TEXT NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (analysis_id) REFERENCES analyses (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS batch_comparisons (
    id TEXT PRIMARY KEY,
    student_id TEXT DEFAULT 'default_student',
    resume_filename TEXT NOT NULL,
    companies_json TEXT NOT NULL,
    results_json TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Pre-003 job_applications layout (missing location, job_type, experience_level, deadline_date, etc.)
CREATE TABLE IF NOT EXISTS job_applications (
    id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL DEFAULT 'default_student',
    company_name TEXT NOT NULL,
    role_title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Applied',
    application_date TEXT NOT NULL,
    job_url TEXT,
    job_description TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Pre-020 users layout (missing terms_version_accepted, terms_accepted_at)
CREATE TABLE IF NOT EXISTS users (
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

CREATE TABLE IF NOT EXISTS cohort_benchmarks (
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

CREATE INDEX IF NOT EXISTS idx_analyses_created_at ON analyses (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_interviews_analysis_id ON interviews (analysis_id);
CREATE INDEX IF NOT EXISTS idx_job_applications_student ON job_applications (student_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_users_email ON users (email);

INSERT INTO users (id, name, email, password_hash, leaderboard_opt_in, is_verified, two_factor_enabled)
VALUES
    ('usr_v1_001', 'Aarav Sharma', 'aarav.sharma@campus.edu', 'pbkdf2:sha256:v1sample1', 1, 1, 0),
    ('usr_v1_002', 'Meera Iyer', 'meera.iyer@campus.edu', 'pbkdf2:sha256:v1sample2', 1, 0, 0);

INSERT INTO analyses (id, resume_filename, company_name, job_description, results_json, student_id, version_number, target_role)
VALUES
    ('ana_v1_001', 'aarav_v1.pdf', 'Microsoft', 'SDE New Grad', '{"ats_score": 78, "match_percentage": 74}', 'usr_v1_001', 1, 'Software Engineer');

INSERT INTO interviews (id, analysis_id, current_question_index, questions_json, answers_json, completed)
VALUES
    ('int_v1_001', 'ana_v1_001', 2, '["Tell me about yourself", "Explain OS paging"]', '["CS senior", "Virtual memory"]', 1);

INSERT INTO batch_comparisons (id, student_id, resume_filename, companies_json, results_json)
VALUES
    ('bat_v1_001', 'usr_v1_001', 'aarav_v1.pdf', '["Microsoft", "Amazon"]', '{"winner": "Microsoft"}');

INSERT INTO job_applications (id, student_id, company_name, role_title, status, application_date, notes)
VALUES
    ('app_v1_001', 'usr_v1_001', 'Microsoft', 'Software Engineer', 'Applied', '2025-11-10', 'Referred by alumnus');

INSERT INTO cohort_benchmarks (id, analysis_id, student_handle, department, grad_year, ats_score, job_match_score, overall_score, target_company, skills_count, tier)
VALUES
    ('coh_v1_001', 'ana_v1_001', 'aarav_s', 'Computer Science', 2026, 78, 74, 76.0, 'Microsoft', 9, 'Silver');

COMMIT;
