"""Career Path Snapshot — current-market comparison across career families.

Named "snapshot" deliberately (not "market opportunity score"): discovery
is a sample of indexed results, not a census of the Iranian job market.
Every number here is reported alongside its sample size, and small samples
are never hidden (see docs/data-quality.md).
"""
from __future__ import annotations

import statistics
from collections import defaultdict

from src.config.settings import load_scoring_config
from src.models.analysis import CareerPathSnapshot
from src.models.candidate import CandidateProfile
from src.models.enums import FitConfidence
from src.models.job import Job
from src.scoring.families import classify_job_career_families, get_career_family_taxonomy
from src.scoring.fit import compute_job_fit
from src.analysis.achievable_fit import compute_near_term_fit


def _sample_confidence(count: int) -> FitConfidence:
    cfg = load_scoring_config()["career_snapshot"]
    if count >= cfg["min_jobs_for_high_sample_confidence"]:
        return FitConfidence.HIGH
    if count >= cfg["min_jobs_for_medium_sample_confidence"]:
        return FitConfidence.MEDIUM
    return FitConfidence.LOW


def compute_career_snapshots(jobs: list[Job], candidate: CandidateProfile) -> list[CareerPathSnapshot]:
    cfg = load_scoring_config()["career_snapshot"]
    high_fit_threshold = cfg["high_fit_threshold"]

    jobs_by_family: dict[str, list[Job]] = defaultdict(list)
    for job in jobs:
        families = classify_job_career_families(job.id, job.title, f"{job.title} {job.snippet} {job.full_text}")
        for f in families:
            jobs_by_family[f.family_id].append(job)

    snapshots: list[CareerPathSnapshot] = []
    for family in get_career_family_taxonomy().all():
        family_jobs = jobs_by_family.get(family.id, [])
        enriched_jobs = [j for j in family_jobs if j.requirements]

        fits = [compute_job_fit(j, candidate) for j in enriched_jobs]
        fits = [f for f in fits if f is not None]

        near_terms = [compute_near_term_fit(j, candidate) for j in enriched_jobs]
        near_terms = [n for n in near_terms if n is not None]

        median_fit = round(statistics.median([f.total for f in fits]), 1) if fits else None
        average_fit = round(statistics.mean([f.total for f in fits]), 1) if fits else None
        pct_high = round(100 * sum(1 for f in fits if f.total >= high_fit_threshold) / len(fits), 1) if fits else None
        gap_sizes = [len(f.missing_required_skills) + len(f.missing_preferred_skills) for f in fits]
        median_gap = round(statistics.median(gap_sizes), 1) if gap_sizes else None
        median_achievable = (
            round(statistics.median([n.achievable_fit_high for n in near_terms]), 1) if near_terms else None
        )

        missing_counts: dict[str, int] = defaultdict(int)
        for f in fits:
            for skill_id in f.missing_required_skills:
                missing_counts[skill_id] += 1
        top_missing = sorted(missing_counts, key=lambda s: missing_counts[s], reverse=True)[:5]

        snapshots.append(
            CareerPathSnapshot(
                family_id=family.id,
                discovered_job_count=len(family_jobs),
                sufficiently_enriched_count=len(enriched_jobs),
                median_current_fit=median_fit,
                average_current_fit=average_fit,
                pct_high_fit_jobs=pct_high,
                median_gap_size=median_gap,
                top_missing_skills=top_missing,
                median_achievable_fit=median_achievable,
                sample_confidence=_sample_confidence(len(family_jobs)),
                notes=(
                    f"Based on {len(family_jobs)} discovered job(s) in the current sample, "
                    f"{len(enriched_jobs)} with sufficient data for fit scoring."
                ),
            )
        )

    snapshots.sort(key=lambda s: s.discovered_job_count, reverse=True)
    return snapshots
