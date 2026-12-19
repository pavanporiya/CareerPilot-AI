BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE users (
    subject VARCHAR, 
    revision INTEGER, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (subject)
);

CREATE INDEX ix_users_created ON users (created);

CREATE TABLE answer_bank (
    key VARCHAR, 
    data BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (key)
);

CREATE INDEX ix_answer_bank_created ON answer_bank (created);

CREATE INDEX ix_answer_bank_owner ON answer_bank (owner);

CREATE TABLE automation_runs (
    name VARCHAR, 
    state VARCHAR, 
    ended FLOAT, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_automation_runs_created ON automation_runs (created);

CREATE INDEX ix_automation_runs_owner ON automation_runs (owner);

CREATE TABLE automation_settings (
    data BYTEA, 
    sandbox BOOLEAN, 
    state VARCHAR, 
    generation INTEGER, 
    heartbeat FLOAT, 
    started FLOAT, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_automation_settings_created ON automation_settings (created);

CREATE INDEX ix_automation_settings_owner ON automation_settings (owner);

CREATE TABLE automation_tasks (
    slot VARCHAR, 
    name VARCHAR, 
    state VARCHAR, 
    attempts INTEGER, 
    lease FLOAT, 
    generation INTEGER, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (slot)
);

CREATE INDEX ix_automation_tasks_created ON automation_tasks (created);

CREATE INDEX ix_automation_tasks_owner ON automation_tasks (owner);

CREATE INDEX ix_automation_tasks_state ON automation_tasks (state);

CREATE TABLE blocked_companies (
    value BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_blocked_companies_created ON blocked_companies (created);

CREATE INDEX ix_blocked_companies_owner ON blocked_companies (owner);

CREATE TABLE certifications (
    value BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_certifications_created ON certifications (created);

CREATE INDEX ix_certifications_owner ON certifications (owner);

CREATE TABLE companies (
    name VARCHAR, 
    key VARCHAR, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (key)
);

CREATE INDEX ix_companies_created ON companies (created);

CREATE INDEX ix_companies_owner ON companies (owner);

CREATE TABLE consent_records (
    generation INTEGER, 
    scope BYTEA, 
    revoked FLOAT, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_consent_records_created ON consent_records (created);

CREATE INDEX ix_consent_records_owner ON consent_records (owner);

CREATE TABLE daily_reports (
    period VARCHAR, 
    data BYTEA, 
    emailed BOOLEAN, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (period)
);

CREATE INDEX ix_daily_reports_created ON daily_reports (created);

CREATE INDEX ix_daily_reports_owner ON daily_reports (owner);

CREATE TABLE education (
    value BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_education_created ON education (created);

CREATE INDEX ix_education_owner ON education (owner);

CREATE TABLE email_accounts (
    tokens BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_email_accounts_created ON email_accounts (created);

CREATE INDEX ix_email_accounts_owner ON email_accounts (owner);

CREATE TABLE error_logs (
    detail BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_error_logs_created ON error_logs (created);

CREATE INDEX ix_error_logs_owner ON error_logs (owner);

CREATE TABLE integration_settings (
    name VARCHAR, 
    config BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (name)
);

CREATE INDEX ix_integration_settings_created ON integration_settings (created);

CREATE INDEX ix_integration_settings_owner ON integration_settings (owner);

CREATE TABLE internships (
    value BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_internships_created ON internships (created);

CREATE INDEX ix_internships_owner ON internships (owner);

CREATE TABLE job_preferences (
    data BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_job_preferences_created ON job_preferences (created);

CREATE INDEX ix_job_preferences_owner ON job_preferences (owner);

CREATE TABLE job_sources (
    name VARCHAR, 
    config BYTEA, 
    checked FLOAT, 
    status VARCHAR, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (name)
);

CREATE INDEX ix_job_sources_created ON job_sources (created);

CREATE INDEX ix_job_sources_owner ON job_sources (owner);

CREATE TABLE notifications (
    text BYTEA, 
    seen BOOLEAN, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_notifications_created ON notifications (created);

CREATE INDEX ix_notifications_owner ON notifications (owner);

CREATE TABLE projects (
    value BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_projects_created ON projects (created);

CREATE INDEX ix_projects_owner ON projects (owner);

CREATE TABLE resumes (
    name BYTEA, 
    content BYTEA, 
    extracted BYTEA, 
    checksum VARCHAR, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (checksum)
);

CREATE INDEX ix_resumes_created ON resumes (created);

CREATE INDEX ix_resumes_owner ON resumes (owner);

CREATE TABLE sessions (
    digest VARCHAR, 
    expires FLOAT, 
    kind VARCHAR, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (digest)
);

CREATE INDEX ix_sessions_created ON sessions (created);

CREATE INDEX ix_sessions_owner ON sessions (owner);

CREATE TABLE skills (
    value BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_skills_created ON skills (created);

CREATE INDEX ix_skills_owner ON skills (owner);

CREATE TABLE work_experience (
    value BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_work_experience_created ON work_experience (created);

CREATE INDEX ix_work_experience_owner ON work_experience (owner);

CREATE TABLE candidate_profiles (
    data BYTEA, 
    verified BOOLEAN, 
    resume INTEGER, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    FOREIGN KEY(resume) REFERENCES resumes (id) ON DELETE SET NULL
);

CREATE INDEX ix_candidate_profiles_created ON candidate_profiles (created);

CREATE INDEX ix_candidate_profiles_owner ON candidate_profiles (owner);

CREATE TABLE jobs (
    company_id INTEGER NOT NULL, 
    source INTEGER NOT NULL, 
    title VARCHAR, 
    url TEXT, 
    canonical VARCHAR, 
    signature VARCHAR, 
    external VARCHAR, 
    details BYTEA, 
    published FLOAT, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(company_id) REFERENCES companies (id) ON DELETE CASCADE, 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    FOREIGN KEY(source) REFERENCES job_sources (id) ON DELETE CASCADE, 
    UNIQUE (canonical), 
    UNIQUE (external), 
    UNIQUE (signature)
);

CREATE INDEX ix_jobs_company_id ON jobs (company_id);

CREATE INDEX ix_jobs_created ON jobs (created);

CREATE INDEX ix_jobs_owner ON jobs (owner);

CREATE INDEX ix_jobs_published ON jobs (published);

CREATE INDEX ix_jobs_source ON jobs (source);

CREATE TABLE applications (
    job INTEGER NOT NULL, 
    status VARCHAR, 
    applied FLOAT, 
    reserved FLOAT, 
    key VARCHAR, 
    thread VARCHAR, 
    reason BYTEA, 
    notes BYTEA, 
    reply BOOLEAN, 
    closed BOOLEAN, 
    question BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(job) REFERENCES jobs (id) ON DELETE CASCADE, 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (key)
);

CREATE INDEX ix_applications_applied ON applications (applied);

CREATE INDEX ix_applications_created ON applications (created);

CREATE UNIQUE INDEX ix_applications_job ON applications (job);

CREATE INDEX ix_applications_owner ON applications (owner);

CREATE INDEX ix_applications_reserved ON applications (reserved);

CREATE INDEX ix_applications_status ON applications (status);

CREATE INDEX ix_applications_thread ON applications (thread);

CREATE TABLE job_matches (
    job INTEGER NOT NULL, 
    score INTEGER, 
    eligible BOOLEAN, 
    info BYTEA, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(job) REFERENCES jobs (id) ON DELETE CASCADE
);

CREATE INDEX ix_job_matches_created ON job_matches (created);

CREATE UNIQUE INDEX ix_job_matches_job ON job_matches (job);

CREATE INDEX ix_job_matches_score ON job_matches (score);

CREATE TABLE activity_logs (
    app INTEGER, 
    text BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(app) REFERENCES applications (id) ON DELETE CASCADE, 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_activity_logs_app ON activity_logs (app);

CREATE INDEX ix_activity_logs_created ON activity_logs (created);

CREATE INDEX ix_activity_logs_owner ON activity_logs (owner);

CREATE TABLE application_answers (
    app INTEGER NOT NULL, 
    data BYTEA, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(app) REFERENCES applications (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_application_answers_app ON application_answers (app);

CREATE INDEX ix_application_answers_created ON application_answers (created);

CREATE TABLE application_proofs (
    app INTEGER NOT NULL, 
    evidence BYTEA, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(app) REFERENCES applications (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_application_proofs_app ON application_proofs (app);

CREATE INDEX ix_application_proofs_created ON application_proofs (created);

CREATE TABLE cover_letters (
    app INTEGER NOT NULL, 
    body BYTEA, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(app) REFERENCES applications (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_cover_letters_app ON cover_letters (app);

CREATE INDEX ix_cover_letters_created ON cover_letters (created);

CREATE TABLE email_messages (
    app INTEGER NOT NULL, 
    remote VARCHAR, 
    category VARCHAR, 
    data BYTEA, 
    owner INTEGER NOT NULL, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(app) REFERENCES applications (id) ON DELETE CASCADE, 
    FOREIGN KEY(owner) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (remote)
);

CREATE INDEX ix_email_messages_app ON email_messages (app);

CREATE INDEX ix_email_messages_created ON email_messages (created);

CREATE INDEX ix_email_messages_owner ON email_messages (owner);

CREATE TABLE follow_ups (
    app INTEGER NOT NULL, 
    ordinal INTEGER, 
    due FLOAT, 
    status VARCHAR, 
    remote VARCHAR, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(app) REFERENCES applications (id) ON DELETE CASCADE, 
    UNIQUE (app, ordinal)
);

CREATE INDEX ix_follow_ups_app ON follow_ups (app);

CREATE INDEX ix_follow_ups_created ON follow_ups (created);

CREATE INDEX ix_follow_ups_due ON follow_ups (due);

CREATE TABLE interviews (
    app INTEGER NOT NULL, 
    details BYTEA, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(app) REFERENCES applications (id) ON DELETE CASCADE
);

CREATE INDEX ix_interviews_app ON interviews (app);

CREATE INDEX ix_interviews_created ON interviews (created);

CREATE TABLE resume_versions (
    app INTEGER NOT NULL, 
    resume INTEGER NOT NULL, 
    data BYTEA, 
    id SERIAL NOT NULL, 
    created FLOAT NOT NULL, 
    updated FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(app) REFERENCES applications (id) ON DELETE CASCADE, 
    FOREIGN KEY(resume) REFERENCES resumes (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_resume_versions_app ON resume_versions (app);

CREATE INDEX ix_resume_versions_created ON resume_versions (created);

CREATE INDEX ix_resume_versions_resume ON resume_versions (resume);

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

COMMIT;

