-- ============================================================================
-- AI Career Market Intelligence & Job Fit Engine — PostgreSQL schema
--
-- Production-target schema. The app itself runs against a lightweight
-- SQLite mirror of this schema by default (src/persistence/sqlite_repository.py)
-- so no PostgreSQL server is required for local development or the sample
-- pipeline — see docs/architecture.md "Persistence" section for why.
--
-- Design notes:
--   * Career-family classification is many-to-many (job_career_families),
--     never a single column on jobs — a role can plausibly belong to more
--     than one family.
--   * Cross-source duplicate listings are grouped via vacancy_groups /
--     job_vacancy_memberships rather than deleted — uncertain matches stay
--     reviewable via match_confidence.
--   * Skill *proficiency* (candidate_skills) is kept separate from skill
--     *evidence* (candidate_skill_evidence) — strong evidence does not
--     imply advanced proficiency.
-- ============================================================================

CREATE TABLE job_sources (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    domain      TEXT NOT NULL,
    country     TEXT NOT NULL DEFAULT 'Iran'
);

CREATE TABLE career_families (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT
);

CREATE TABLE skills (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    category    TEXT NOT NULL
);

CREATE TABLE discovery_runs (
    id                      TEXT PRIMARY KEY,
    mode                    TEXT NOT NULL,               -- fixture / mock / live
    started_at              TIMESTAMPTZ NOT NULL,
    finished_at             TIMESTAMPTZ,
    queries_executed        INTEGER NOT NULL DEFAULT 0,
    web_searches_performed  INTEGER NOT NULL DEFAULT 0,
    jobs_discovered         INTEGER NOT NULL DEFAULT 0,
    relevant_jobs           INTEGER NOT NULL DEFAULT 0,
    llm_processed_jobs      INTEGER NOT NULL DEFAULT 0,
    estimated_cost_usd      NUMERIC(10,6),                -- NULL = cost unavailable (e.g. fixture mode)
    notes                   TEXT
);

CREATE TABLE vacancy_groups (
    id                  TEXT PRIMARY KEY,
    canonical_title      TEXT NOT NULL,
    canonical_company     TEXT
);

CREATE TABLE api_usage (
    id                          BIGSERIAL PRIMARY KEY,
    discovery_run_id            TEXT NOT NULL REFERENCES discovery_runs(id) ON DELETE CASCADE,
    call_type                   TEXT NOT NULL,            -- web_search / llm_extraction
    web_search_requests         INTEGER,
    input_tokens                INTEGER,
    output_tokens                INTEGER,
    estimated_search_cost_usd   NUMERIC(10,6),
    estimated_token_cost_usd    NUMERIC(10,6)
);

CREATE TABLE jobs (
    id                          TEXT PRIMARY KEY,
    discovery_run_id            TEXT REFERENCES discovery_runs(id) ON DELETE SET NULL,
    source_id                   TEXT NOT NULL REFERENCES job_sources(id),
    source_job_id               TEXT,
    source_url                  TEXT NOT NULL,
    title                       TEXT NOT NULL,
    normalized_title            TEXT,
    company                     TEXT,
    location                    TEXT,
    snippet                     TEXT,
    full_text                   TEXT,
    seniority                   TEXT,
    employment_type             TEXT,
    work_mode                   TEXT NOT NULL DEFAULT 'unknown',
    domain                      TEXT,
    experience_requirement_years NUMERIC(4,1),
    education_requirement       TEXT,
    responsibilities_summary    TEXT,

    discovery_method            TEXT NOT NULL,
    discovery_query             TEXT,
    discovered_at                TIMESTAMPTZ NOT NULL,
    first_seen_at                TIMESTAMPTZ NOT NULL,
    last_seen_at                 TIMESTAMPTZ NOT NULL,
    published_at                 TIMESTAMPTZ,
    activity_status             TEXT NOT NULL DEFAULT 'unknown',

    completeness                TEXT NOT NULL DEFAULT 'discovery_only',
    enrichment_sources           TEXT[],                   -- e.g. {fixture_full_text_extraction, llm_extraction}

    vacancy_group_id            TEXT REFERENCES vacancy_groups(id),

    UNIQUE (source_id, source_job_id)
);
CREATE INDEX idx_jobs_source ON jobs(source_id);
CREATE INDEX idx_jobs_completeness ON jobs(completeness);
CREATE INDEX idx_jobs_activity_status ON jobs(activity_status);

CREATE TABLE job_career_families (
    job_id                  TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    family_id               TEXT NOT NULL REFERENCES career_families(id),
    is_primary               BOOLEAN NOT NULL DEFAULT FALSE,
    confidence               NUMERIC(4,3) NOT NULL,
    classification_method    TEXT NOT NULL,
    PRIMARY KEY (job_id, family_id)
);

CREATE TABLE job_skill_requirements (
    id                  BIGSERIAL PRIMARY KEY,
    job_id              TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    skill_id            TEXT NOT NULL REFERENCES skills(id),
    requirement_type    TEXT NOT NULL,             -- required / preferred / contextual
    required_level      TEXT,                       -- NULL when the ad doesn't state a bar
    is_hard_requirement  BOOLEAN NOT NULL DEFAULT FALSE,
    evidence_text        TEXT,
    confidence           NUMERIC(4,3) NOT NULL DEFAULT 0.7
);
CREATE INDEX idx_jsr_job ON job_skill_requirements(job_id);
CREATE INDEX idx_jsr_skill ON job_skill_requirements(skill_id);

CREATE TABLE job_vacancy_memberships (
    job_id              TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    vacancy_group_id     TEXT NOT NULL REFERENCES vacancy_groups(id) ON DELETE CASCADE,
    match_method          TEXT NOT NULL,             -- exact_source_id / cross_source_heuristic_fuzzy / singleton / manual
    match_confidence      NUMERIC(4,3) NOT NULL DEFAULT 1.0,
    PRIMARY KEY (job_id, vacancy_group_id)
);

CREATE TABLE candidate_profiles (
    id                              TEXT PRIMARY KEY,
    name                             TEXT NOT NULL,
    years_professional_experience    NUMERIC(4,1) NOT NULL DEFAULT 0,
    target_locations                 TEXT[],
    open_to_work_modes               TEXT[],
    domain_strengths                 TEXT[],
    notes                            TEXT
);

CREATE TABLE candidate_education (
    id                  BIGSERIAL PRIMARY KEY,
    candidate_id         TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    degree               TEXT NOT NULL,
    field                TEXT NOT NULL,
    institution           TEXT,
    level                 TEXT
);

CREATE TABLE candidate_skills (
    candidate_id        TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    skill_id             TEXT NOT NULL REFERENCES skills(id),
    proficiency           TEXT NOT NULL,             -- none / basic / working / proficient / advanced
    notes                 TEXT,
    PRIMARY KEY (candidate_id, skill_id)
);

CREATE TABLE candidate_skill_evidence (
    id                  BIGSERIAL PRIMARY KEY,
    candidate_id         TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    skill_id             TEXT NOT NULL REFERENCES skills(id),
    evidence_source       TEXT NOT NULL,             -- education / project / research / work / coursework / self_assessment
    evidence_strength     TEXT NOT NULL,             -- weak / moderate / strong
    description            TEXT
);

CREATE TABLE fit_scores (
    id                          BIGSERIAL PRIMARY KEY,
    job_id                       TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    candidate_id                  TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    total                         NUMERIC(5,2) NOT NULL,
    required_competencies         NUMERIC(5,2) NOT NULL,
    preferred_competencies        NUMERIC(5,2) NOT NULL,
    experience_alignment          NUMERIC(5,2) NOT NULL,
    education_alignment           NUMERIC(5,2) NOT NULL,
    domain_alignment               NUMERIC(5,2) NOT NULL,
    location_work_mode             NUMERIC(5,2) NOT NULL,
    confidence                     TEXT NOT NULL,      -- low / medium / high
    computed_at                     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (job_id, candidate_id)
);

CREATE TABLE discovery_relevance_scores (
    job_id              TEXT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
    total                 NUMERIC(5,2) NOT NULL,
    title_relevance        NUMERIC(5,2) NOT NULL,
    family_match           NUMERIC(5,2) NOT NULL,
    skill_keyword_overlap  NUMERIC(5,2) NOT NULL,
    domain_relevance       NUMERIC(5,2) NOT NULL,
    location_relevance     NUMERIC(5,2) NOT NULL
);
