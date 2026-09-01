"""SQLite repository — the zero-setup persistence backend.

Persists one full pipeline run's output (jobs, requirements, career-family
classification, vacancy groups, candidate profile, fit scores, discovery
relevance scores, and run/cost metadata) into a SQLite database that mirrors
sql/schema.sql. Not an ORM — plain sqlite3 + explicit SQL, since the whole
point of this layer is to be a small, readable, portfolio-legible piece of
real SQL usage rather than a hidden abstraction.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from src.models.analysis import SkillGapEntry
from src.models.candidate import CandidateProfile
from src.models.career import JobCareerFamily
from src.models.job import Job, VacancyGroup, VacancyMembership
from src.models.run import DiscoveryRun
from src.models.scoring import DiscoveryRelevanceScore, FitScore
from src.persistence.sqlite_schema import SQLITE_SCHEMA


class SQLiteRepository:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SQLITE_SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "SQLiteRepository":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- reference data ----------------------------------------------------

    def upsert_job_sources(self, sources: list[dict]) -> None:
        with closing(self.conn.cursor()) as cur:
            cur.executemany(
                "INSERT OR REPLACE INTO job_sources (id, name, domain, country) VALUES (?, ?, ?, ?)",
                [(s["id"], s["name"], s["domain"], s.get("country", "Iran")) for s in sources],
            )
        self.conn.commit()

    def upsert_career_families(self, families: list[dict]) -> None:
        with closing(self.conn.cursor()) as cur:
            cur.executemany(
                "INSERT OR REPLACE INTO career_families (id, name, description) VALUES (?, ?, ?)",
                [(f["id"], f["name"], f.get("description", "")) for f in families],
            )
        self.conn.commit()

    def upsert_skills(self, skills: list[dict]) -> None:
        with closing(self.conn.cursor()) as cur:
            cur.executemany(
                "INSERT OR REPLACE INTO skills (id, name, category) VALUES (?, ?, ?)",
                [(s["id"], s["name"], s["category"]) for s in skills],
            )
        self.conn.commit()

    # -- candidate -----------------------------------------------------------

    def save_candidate(self, candidate: CandidateProfile) -> None:
        cur = self.conn.cursor()
        cur.execute(
            """INSERT OR REPLACE INTO candidate_profiles
               (id, name, years_professional_experience, target_locations, open_to_work_modes, domain_strengths, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                candidate.id,
                candidate.name,
                candidate.years_professional_experience,
                json.dumps(candidate.target_locations),
                json.dumps(candidate.open_to_work_modes),
                json.dumps(candidate.domain_strengths),
                candidate.notes,
            ),
        )
        cur.execute("DELETE FROM candidate_education WHERE candidate_id = ?", (candidate.id,))
        cur.executemany(
            "INSERT INTO candidate_education (candidate_id, degree, field, institution, level) VALUES (?, ?, ?, ?, ?)",
            [(candidate.id, e.degree, e.field, e.institution, e.level) for e in candidate.education],
        )
        cur.execute("DELETE FROM candidate_skills WHERE candidate_id = ?", (candidate.id,))
        cur.executemany(
            "INSERT INTO candidate_skills (candidate_id, skill_id, proficiency, notes) VALUES (?, ?, ?, ?)",
            [(candidate.id, s.skill_id, s.proficiency.value, s.notes) for s in candidate.skills],
        )
        cur.execute("DELETE FROM candidate_skill_evidence WHERE candidate_id = ?", (candidate.id,))
        cur.executemany(
            """INSERT INTO candidate_skill_evidence
               (candidate_id, skill_id, evidence_source, evidence_strength, description) VALUES (?, ?, ?, ?, ?)""",
            [(candidate.id, e.skill_id, e.evidence_source.value, e.evidence_strength.value, e.description) for e in candidate.evidence],
        )
        self.conn.commit()

    # -- jobs ------------------------------------------------------------

    def save_jobs(self, jobs: list[Job], discovery_run_id: str | None = None) -> None:
        cur = self.conn.cursor()
        for job in jobs:
            cur.execute(
                """INSERT OR REPLACE INTO jobs (
                    id, discovery_run_id, source_id, source_job_id, source_url, title, normalized_title,
                    company, location, snippet, full_text, seniority, employment_type, work_mode, domain,
                    experience_requirement_years, education_requirement, responsibilities_summary,
                    discovery_method, discovery_query, discovered_at, first_seen_at, last_seen_at,
                    published_at, activity_status, completeness, enrichment_sources, vacancy_group_id
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    job.id, discovery_run_id, job.source, job.source_job_id, job.source_url, job.title,
                    job.normalized_title, job.company, job.location, job.snippet, job.full_text, job.seniority,
                    job.employment_type, job.work_mode.value, job.domain, job.experience_requirement_years,
                    job.education_requirement, job.responsibilities_summary, job.discovery_method.value,
                    job.discovery_query, job.discovered_at.isoformat(), job.first_seen_at.isoformat(),
                    job.last_seen_at.isoformat(), job.published_at.isoformat() if job.published_at else None,
                    job.activity_status.value, job.completeness.value, json.dumps(job.enrichment_sources),
                    job.vacancy_group_id,
                ),
            )
            cur.execute("DELETE FROM job_skill_requirements WHERE job_id = ?", (job.id,))
            cur.executemany(
                """INSERT INTO job_skill_requirements
                   (job_id, skill_id, requirement_type, required_level, is_hard_requirement, evidence_text, confidence)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        job.id, r.skill_id, r.requirement_type.value,
                        r.required_level.value if r.required_level else None,
                        int(r.is_hard_requirement), r.evidence_text, r.confidence,
                    )
                    for r in job.requirements
                ],
            )
        self.conn.commit()

    def save_job_career_families(self, classifications: list[JobCareerFamily]) -> None:
        cur = self.conn.cursor()
        for c in classifications:
            cur.execute(
                """INSERT OR REPLACE INTO job_career_families (job_id, family_id, is_primary, confidence, classification_method)
                   VALUES (?, ?, ?, ?, ?)""",
                (c.job_id, c.family_id, int(c.is_primary), c.confidence, c.classification_method),
            )
        self.conn.commit()

    def save_vacancy_groups(self, groups: list[VacancyGroup]) -> None:
        """Insert vacancy groups only. Call BEFORE save_jobs (jobs.vacancy_group_id
        references this table) — see save_vacancy_memberships for the reverse
        ordering constraint (memberships reference jobs.id).
        """
        cur = self.conn.cursor()
        cur.executemany(
            "INSERT OR REPLACE INTO vacancy_groups (id, canonical_title, canonical_company) VALUES (?, ?, ?)",
            [(g.id, g.canonical_title, g.canonical_company) for g in groups],
        )
        self.conn.commit()

    def save_vacancy_memberships(self, memberships: list[VacancyMembership]) -> None:
        """Insert vacancy memberships. Call AFTER save_jobs (memberships
        reference jobs.id).
        """
        cur = self.conn.cursor()
        cur.executemany(
            "INSERT OR REPLACE INTO job_vacancy_memberships (job_id, vacancy_group_id, match_method, match_confidence) VALUES (?, ?, ?, ?)",
            [(m.job_id, m.vacancy_group_id, m.match_method, m.match_confidence) for m in memberships],
        )
        self.conn.commit()

    # -- scoring -------------------------------------------------------------

    def save_fit_scores(self, fits: list[FitScore]) -> None:
        cur = self.conn.cursor()
        cur.executemany(
            """INSERT OR REPLACE INTO fit_scores (
                job_id, candidate_id, total, required_competencies, preferred_competencies,
                experience_alignment, education_alignment, domain_alignment, location_work_mode,
                confidence, computed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))""",
            [
                (
                    f.job_id, f.candidate_id, f.total, f.components.required_competencies,
                    f.components.preferred_competencies, f.components.experience_alignment,
                    f.components.education_alignment, f.components.domain_alignment,
                    f.components.location_work_mode, f.confidence.value,
                )
                for f in fits
            ],
        )
        self.conn.commit()

    def save_relevance_scores(self, scores: list[DiscoveryRelevanceScore]) -> None:
        cur = self.conn.cursor()
        cur.executemany(
            """INSERT OR REPLACE INTO discovery_relevance_scores
               (job_id, total, title_relevance, family_match, skill_keyword_overlap, domain_relevance, location_relevance)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [(s.job_id, s.total, s.title_relevance, s.family_match, s.skill_keyword_overlap, s.domain_relevance, s.location_relevance) for s in scores],
        )
        self.conn.commit()

    def save_discovery_run(self, run: DiscoveryRun) -> None:
        cost = run.cost.total_cost_usd if run.cost else None
        cur = self.conn.cursor()
        cur.execute(
            """INSERT OR REPLACE INTO discovery_runs (
                id, mode, started_at, finished_at, queries_executed, web_searches_performed,
                jobs_discovered, relevant_jobs, llm_processed_jobs, estimated_cost_usd, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                run.id, run.mode, run.started_at.isoformat(), run.finished_at.isoformat() if run.finished_at else None,
                len(run.queries_executed), run.web_searches_performed, run.jobs_discovered, run.relevant_jobs,
                run.llm_processed_jobs, cost, run.notes,
            ),
        )
        if run.cost:
            cur.executemany(
                """INSERT INTO api_usage (
                    discovery_run_id, call_type, web_search_requests, input_tokens, output_tokens,
                    estimated_search_cost_usd, estimated_token_cost_usd
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                [
                    (run.id, u.call_type, u.web_search_requests, u.input_tokens, u.output_tokens,
                     u.estimated_search_cost_usd, u.estimated_token_cost_usd)
                    for u in run.cost.usages
                ],
            )
        self.conn.commit()

    # -- read helpers ------------------------------------------------------

    def count_rows(self, table: str) -> int:
        cur = self.conn.execute(f"SELECT COUNT(*) FROM {table}")  # noqa: S608 - internal, fixed table names only
        return cur.fetchone()[0]
