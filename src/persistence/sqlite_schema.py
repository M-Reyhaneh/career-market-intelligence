"""SQLite mirror of sql/schema.sql.

Zero-setup development/demo backend — no PostgreSQL server required. Same
table/column names as the Postgres schema (arrays and NUMERIC become
JSON-encoded TEXT / REAL, and there is no server-side `now()`), so anyone
reading both side by side sees the same model. See docs/architecture.md.
"""
from __future__ import annotations

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS job_sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    domain TEXT NOT NULL,
    country TEXT NOT NULL DEFAULT 'Iran'
);

CREATE TABLE IF NOT EXISTS career_families (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS skills (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vacancy_groups (
    id TEXT PRIMARY KEY,
    canonical_title TEXT NOT NULL,
    canonical_company TEXT
);

CREATE TABLE IF NOT EXISTS discovery_runs (
    id TEXT PRIMARY KEY,
    mode TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    queries_executed INTEGER NOT NULL DEFAULT 0,
    web_searches_performed INTEGER NOT NULL DEFAULT 0,
    jobs_discovered INTEGER NOT NULL DEFAULT 0,
    relevant_jobs INTEGER NOT NULL DEFAULT 0,
    llm_processed_jobs INTEGER NOT NULL DEFAULT 0,
    estimated_cost_usd REAL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS api_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discovery_run_id TEXT NOT NULL REFERENCES discovery_runs(id) ON DELETE CASCADE,
    call_type TEXT NOT NULL,
    web_search_requests INTEGER,
    input_tokens INTEGER,
    output_tokens INTEGER,
    estimated_search_cost_usd REAL,
    estimated_token_cost_usd REAL
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    discovery_run_id TEXT REFERENCES discovery_runs(id) ON DELETE SET NULL,
    source_id TEXT NOT NULL REFERENCES job_sources(id),
    source_job_id TEXT,
    source_url TEXT NOT NULL,
    title TEXT NOT NULL,
    normalized_title TEXT,
    company TEXT,
    location TEXT,
    snippet TEXT,
    full_text TEXT,
    seniority TEXT,
    employment_type TEXT,
    work_mode TEXT NOT NULL DEFAULT 'unknown',
    domain TEXT,
    experience_requirement_years REAL,
    education_requirement TEXT,
    responsibilities_summary TEXT,
    discovery_method TEXT NOT NULL,
    discovery_query TEXT,
    discovered_at TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    published_at TEXT,
    activity_status TEXT NOT NULL DEFAULT 'unknown',
    completeness TEXT NOT NULL DEFAULT 'discovery_only',
    enrichment_sources TEXT,
    vacancy_group_id TEXT REFERENCES vacancy_groups(id)
);
CREATE INDEX IF NOT EXISTS idx_jobs_source ON jobs(source_id);
CREATE INDEX IF NOT EXISTS idx_jobs_completeness ON jobs(completeness);

CREATE TABLE IF NOT EXISTS job_career_families (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    family_id TEXT NOT NULL REFERENCES career_families(id),
    is_primary INTEGER NOT NULL DEFAULT 0,
    confidence REAL NOT NULL,
    classification_method TEXT NOT NULL,
    PRIMARY KEY (job_id, family_id)
);

CREATE TABLE IF NOT EXISTS job_skill_requirements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    skill_id TEXT NOT NULL REFERENCES skills(id),
    requirement_type TEXT NOT NULL,
    required_level TEXT,
    is_hard_requirement INTEGER NOT NULL DEFAULT 0,
    evidence_text TEXT,
    confidence REAL NOT NULL DEFAULT 0.7
);
CREATE INDEX IF NOT EXISTS idx_jsr_job ON job_skill_requirements(job_id);
CREATE INDEX IF NOT EXISTS idx_jsr_skill ON job_skill_requirements(skill_id);

CREATE TABLE IF NOT EXISTS job_vacancy_memberships (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    vacancy_group_id TEXT NOT NULL REFERENCES vacancy_groups(id) ON DELETE CASCADE,
    match_method TEXT NOT NULL,
    match_confidence REAL NOT NULL DEFAULT 1.0,
    PRIMARY KEY (job_id, vacancy_group_id)
);

CREATE TABLE IF NOT EXISTS candidate_profiles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    years_professional_experience REAL NOT NULL DEFAULT 0,
    target_locations TEXT,
    open_to_work_modes TEXT,
    domain_strengths TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS candidate_education (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    degree TEXT NOT NULL,
    field TEXT NOT NULL,
    institution TEXT,
    level TEXT
);

CREATE TABLE IF NOT EXISTS candidate_skills (
    candidate_id TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    skill_id TEXT NOT NULL REFERENCES skills(id),
    proficiency TEXT NOT NULL,
    notes TEXT,
    PRIMARY KEY (candidate_id, skill_id)
);

CREATE TABLE IF NOT EXISTS candidate_skill_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    skill_id TEXT NOT NULL REFERENCES skills(id),
    evidence_source TEXT NOT NULL,
    evidence_strength TEXT NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS fit_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    candidate_id TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    total REAL NOT NULL,
    required_competencies REAL NOT NULL,
    preferred_competencies REAL NOT NULL,
    experience_alignment REAL NOT NULL,
    education_alignment REAL NOT NULL,
    domain_alignment REAL NOT NULL,
    location_work_mode REAL NOT NULL,
    confidence TEXT NOT NULL,
    computed_at TEXT NOT NULL,
    UNIQUE (job_id, candidate_id)
);

CREATE TABLE IF NOT EXISTS discovery_relevance_scores (
    job_id TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    total REAL NOT NULL,
    title_relevance REAL NOT NULL,
    family_match REAL NOT NULL,
    skill_keyword_overlap REAL NOT NULL,
    domain_relevance REAL NOT NULL,
    location_relevance REAL NOT NULL
);
"""
