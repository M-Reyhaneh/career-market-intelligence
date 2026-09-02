"""End-to-end pipeline orchestration.

Single source of truth for "discovery -> normalization -> dedup -> relevance
-> extraction -> fit -> skill gap -> skill unlock -> career snapshot ->
project recommendations -> persistence" so scripts/run_sample_pipeline.py,
the Streamlit app, and tests all run the exact same logic instead of three
slowly-diverging copies of it.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from src.analysis.achievable_fit import compute_near_term_fit
from src.analysis.career_snapshot import compute_career_snapshots
from src.analysis.dedup import deduplicate_jobs
from src.analysis.skill_gap import aggregate_skill_gaps
from src.analysis.skill_unlock import simulate_skill_unlock
from src.collection.base import DiscoveryProvider, QueryConfig
from src.collection.factory import build_discovery_provider
from src.collection.queries import load_all_queries, load_core_queries
from src.config.settings import (
    REPO_ROOT,
    Settings,
    get_settings,
    load_career_families_config,
    load_queries_config,
    load_skills_config,
)
from src.extraction.pipeline import enrich_job
from src.models.analysis import CareerPathSnapshot, NearTermAchievableFit, SkillGapEntry, SkillUnlockResult
from src.models.candidate import CandidateProfile
from src.models.career import JobCareerFamily
from src.models.job import Job, VacancyGroup, VacancyMembership
from src.models.recommendation import JobApplyClassification, ProjectRecommendation
from src.models.run import CostRecord, DiscoveryRun
from src.models.scoring import DiscoveryRelevanceScore, FitScore
from src.recommendations.apply_classifier import classify_apply_recommendation
from src.recommendations.portfolio_gap_solver import generate_project_recommendations
from src.scoring.families import classify_job_career_families
from src.scoring.fit import compute_job_fit
from src.scoring.relevance import score_discovery_relevance

DEFAULT_CANDIDATE_PATH = REPO_ROOT / "data" / "sample" / "candidate_profile.json"
DEFAULT_ENRICHED_TEXT_PATH = REPO_ROOT / "data" / "fixtures" / "enriched_descriptions.json"


def load_sample_candidate(path: Path | None = None) -> CandidateProfile:
    with open(path or DEFAULT_CANDIDATE_PATH, "r", encoding="utf-8") as fh:
        return CandidateProfile(**json.load(fh))


def load_enriched_texts(path: Path | None = None) -> dict[str, str]:
    with open(path or DEFAULT_ENRICHED_TEXT_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)["descriptions"]


@dataclass
class PipelineResult:
    discovery_run: DiscoveryRun
    candidate: CandidateProfile
    jobs: list[Job]
    career_family_classifications: list[JobCareerFamily]
    vacancy_groups: list[VacancyGroup]
    vacancy_memberships: list[VacancyMembership]
    relevance_scores: dict[str, DiscoveryRelevanceScore]
    fit_scores: dict[str, FitScore]
    near_term_fits: dict[str, NearTermAchievableFit]
    apply_classifications: dict[str, JobApplyClassification]
    skill_gaps: list[SkillGapEntry]
    skill_unlocks: list[SkillUnlockResult]
    career_snapshots: list[CareerPathSnapshot]
    project_recommendations: list[ProjectRecommendation]
    relevance_threshold: float = 40.0

    @property
    def relevant_jobs(self) -> list[Job]:
        return [j for j in self.jobs if self.relevance_scores[j.id].total >= self.relevance_threshold]


def _assemble_pipeline_result(
    *,
    jobs: list[Job],
    candidate: CandidateProfile,
    discovery_run: DiscoveryRun,
    relevance_threshold: float,
    top_n_unlock_candidates: int,
) -> PipelineResult:
    """Everything downstream of "we have a list of `Job`s" — shared by
    `run_pipeline()` (fixture/mock/live discovery) and
    `run_real_sample_pipeline()` (the tracked real-market fixture) so both
    run the exact same scoring/analysis logic, never a parallel copy of it.
    """
    relevance_list = [score_discovery_relevance(j) for j in jobs]
    relevance_scores = {r.job_id: r for r in relevance_list}

    career_family_classifications: list[JobCareerFamily] = []
    for job in jobs:
        career_family_classifications.extend(
            classify_job_career_families(job.id, job.title, f"{job.title} {job.snippet} {job.full_text}")
        )

    vacancy_groups, vacancy_memberships = deduplicate_jobs(jobs)
    group_by_job = {m.job_id: m.vacancy_group_id for m in vacancy_memberships}
    for job in jobs:
        job.vacancy_group_id = group_by_job.get(job.id)

    fit_list = [compute_job_fit(j, candidate) for j in jobs]
    fit_scores = {f.job_id: f for f in fit_list if f is not None}

    near_term_list = [compute_near_term_fit(j, candidate) for j in jobs]
    near_term_fits = {n.job_id: n for n in near_term_list if n is not None}

    apply_classifications = {job_id: classify_apply_recommendation(fit) for job_id, fit in fit_scores.items()}

    skill_gaps = aggregate_skill_gaps(jobs, candidate)
    top_gap_skill_ids = [g.skill_id for g in skill_gaps[:top_n_unlock_candidates]]
    skill_unlocks = simulate_skill_unlock(jobs, candidate, top_gap_skill_ids)

    career_snapshots = compute_career_snapshots(jobs, candidate)
    project_recommendations = generate_project_recommendations(skill_gaps)

    return PipelineResult(
        discovery_run=discovery_run,
        candidate=candidate,
        jobs=jobs,
        career_family_classifications=career_family_classifications,
        vacancy_groups=vacancy_groups,
        vacancy_memberships=vacancy_memberships,
        relevance_scores=relevance_scores,
        fit_scores=fit_scores,
        near_term_fits=near_term_fits,
        apply_classifications=apply_classifications,
        skill_gaps=skill_gaps,
        skill_unlocks=skill_unlocks,
        career_snapshots=career_snapshots,
        project_recommendations=project_recommendations,
        relevance_threshold=relevance_threshold,
    )


def run_pipeline(
    *,
    settings: Settings | None = None,
    discovery_mode: str | None = None,
    candidate: CandidateProfile | None = None,
    provider: DiscoveryProvider | None = None,
    queries: list[QueryConfig] | None = None,
    relevance_threshold: float = 40.0,
    top_n_unlock_candidates: int = 15,
) -> PipelineResult:
    settings = settings or get_settings()
    run_id = f"run_{uuid4().hex[:10]}"
    started_at = datetime.now(timezone.utc)

    provider = provider or build_discovery_provider(settings, run_id=run_id, mode=discovery_mode)
    if queries is None:
        # Live discovery defaults to the compact CORE query set (cost/credit
        # efficiency — see docs/data-sources.md). Fixture/mock modes cost
        # nothing, so they keep requesting the full taxonomy: fixture
        # matching is by query id against data/fixtures/discovery_results.json,
        # so this has no effect on which fixture jobs are returned, and
        # never shrinks the offline sample pipeline's output.
        queries = load_core_queries() if provider.mode == "live" else load_all_queries()
    discovery_result = provider.discover(queries)

    enriched_texts = load_enriched_texts() if provider.mode == "fixture" else {}
    jobs = [enrich_job(dj, enriched_texts.get(dj.id)) for dj in discovery_result.jobs]

    candidate = candidate or load_sample_candidate()

    finished_at = datetime.now(timezone.utc)
    relevant_count = sum(1 for j in jobs if score_discovery_relevance(j).total >= relevance_threshold)

    discovery_run = DiscoveryRun(
        id=run_id,
        mode=provider.mode,
        started_at=started_at,
        finished_at=finished_at,
        queries_executed=discovery_result.queries_executed,
        web_searches_performed=discovery_result.web_searches_performed,
        jobs_discovered=len(jobs),
        relevant_jobs=relevant_count,
        llm_processed_jobs=sum(1 for j in jobs if j.is_llm_extracted),
        cost=CostRecord(run_id=run_id, usages=discovery_result.usages, budget_usd=settings.project_api_budget_usd),
        notes=discovery_result.notes,
    )

    return _assemble_pipeline_result(
        jobs=jobs,
        candidate=candidate,
        discovery_run=discovery_run,
        relevance_threshold=relevance_threshold,
        top_n_unlock_candidates=top_n_unlock_candidates,
    )


def run_real_sample_pipeline(
    *,
    candidate: CandidateProfile | None = None,
    relevance_threshold: float = 40.0,
    top_n_unlock_candidates: int = 15,
) -> PipelineResult:
    """Runs the exact same scoring/analysis pipeline as `run_pipeline()`,
    but over the tracked REAL market sample fixture (one live Tavily
    discovery pass + a small pilot enrichment pass, see
    src/collection/real_sample.py) instead of synthetic sample data or a
    fresh (costed) live call. Zero network calls, $0 cost — this is the
    "develop against real data without repeating live search" path called
    for in PROJECT_STATUS.md.
    """
    from src.collection.real_sample import load_real_sample_jobs

    run_id = f"real_sample_{uuid4().hex[:10]}"
    started_at = datetime.now(timezone.utc)

    jobs, raw = load_real_sample_jobs()
    candidate = candidate or load_sample_candidate()

    finished_at = datetime.now(timezone.utc)
    relevant_count = sum(1 for j in jobs if score_discovery_relevance(j).total >= relevance_threshold)

    discovery_run = DiscoveryRun(
        id=run_id,
        mode="real_sample_fixture",
        started_at=started_at,
        finished_at=finished_at,
        queries_executed=raw.get("discovery_queries", []),
        web_searches_performed=0,
        jobs_discovered=len(jobs),
        relevant_jobs=relevant_count,
        llm_processed_jobs=0,
        cost=CostRecord(run_id=run_id, usages=[], budget_usd=0.0),
        notes=(
            f"REAL MARKET SAMPLE (not a census) — replayed from a tracked, sanitized capture of one live "
            f"Tavily discovery pass ({', '.join(raw.get('discovery_queries', []))}) captured "
            f"{raw.get('captured_at', 'unknown time')}, plus a {len(raw.get('pilot_enrichment', {}))}-job "
            f"pilot enrichment pass. Zero live calls this run."
        ),
    )

    return _assemble_pipeline_result(
        jobs=jobs,
        candidate=candidate,
        discovery_run=discovery_run,
        relevance_threshold=relevance_threshold,
        top_n_unlock_candidates=top_n_unlock_candidates,
    )


def persist_pipeline_result(result: PipelineResult, db_path: str | Path) -> None:
    from src.persistence.repository import SQLiteRepository

    with SQLiteRepository(db_path) as repo:
        repo.upsert_job_sources(load_queries_config()["sources"])
        repo.upsert_career_families(load_career_families_config())
        repo.upsert_skills(load_skills_config())
        repo.save_candidate(result.candidate)
        repo.save_discovery_run(result.discovery_run)
        repo.save_vacancy_groups(result.vacancy_groups)
        repo.save_jobs(result.jobs, discovery_run_id=result.discovery_run.id)
        repo.save_job_career_families(result.career_family_classifications)
        repo.save_vacancy_memberships(result.vacancy_memberships)
        repo.save_fit_scores(list(result.fit_scores.values()))
        repo.save_relevance_scores(list(result.relevance_scores.values()))
