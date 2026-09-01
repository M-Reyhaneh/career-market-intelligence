"""Skill Unlock simulation.

For each candidate-missing skill, simulates the candidate acquiring it (at
a configurable target proficiency) and recomputes Current Job Fit for every
job that mentions that skill, to answer: "which missing skill would unlock
the largest number of relevant opportunities?"

This is explicitly a SIMULATION over the deterministic fit model, not a
causal guarantee that learning a skill produces these outcomes.
"""
from __future__ import annotations

from src.config.settings import load_scoring_config
from src.models.analysis import SkillUnlockResult
from src.models.candidate import CandidateProfile
from src.models.enums import Proficiency
from src.models.job import Job
from src.models.skill import CandidateSkill
from src.scoring.fit import compute_job_fit


def _jobs_mentioning_skill(jobs: list[Job], skill_id: str) -> list[Job]:
    return [j for j in jobs if any(r.skill_id == skill_id for r in j.requirements)]


def _with_skill(candidate: CandidateProfile, skill_id: str, proficiency: Proficiency) -> CandidateProfile:
    updated = candidate.model_copy(deep=True)
    updated.skills = [s for s in updated.skills if s.skill_id != skill_id]
    updated.skills.append(CandidateSkill(skill_id=skill_id, proficiency=proficiency, notes="simulated (Skill Unlock)"))
    return updated


def simulate_skill_unlock(jobs: list[Job], candidate: CandidateProfile, skill_ids: list[str]) -> list[SkillUnlockResult]:
    cfg = load_scoring_config()["skill_unlock"]
    target_proficiency = Proficiency(cfg["simulated_target_proficiency"])
    target_threshold = cfg["target_fit_threshold"]

    eligible_jobs = [j for j in jobs if j.requirements]
    results: list[SkillUnlockResult] = []

    for skill_id in skill_ids:
        relevant_jobs = _jobs_mentioning_skill(eligible_jobs, skill_id)
        if not relevant_jobs:
            results.append(
                SkillUnlockResult(
                    skill_id=skill_id,
                    jobs_requiring_skill=0,
                    solo_unlock_count=0,
                    partial_help_count=0,
                    average_fit_improvement=0.0,
                    jobs_crossing_target_threshold=[],
                )
            )
            continue

        simulated_candidate = _with_skill(candidate, skill_id, target_proficiency)

        solo_unlock, partial_help, crossing = 0, 0, []
        improvements: list[float] = []

        for job in relevant_jobs:
            baseline_fit = compute_job_fit(job, candidate)
            simulated_fit = compute_job_fit(job, simulated_candidate)
            if baseline_fit is None or simulated_fit is None:
                continue

            improvement = simulated_fit.total - baseline_fit.total
            improvements.append(improvement)

            crossed = baseline_fit.total < target_threshold <= simulated_fit.total
            if crossed:
                solo_unlock += 1
                crossing.append(job.id)
            elif improvement > 0 and simulated_fit.total < target_threshold:
                partial_help += 1

        avg_improvement = round(sum(improvements) / len(improvements), 2) if improvements else 0.0

        results.append(
            SkillUnlockResult(
                skill_id=skill_id,
                jobs_requiring_skill=len(relevant_jobs),
                solo_unlock_count=solo_unlock,
                partial_help_count=partial_help,
                average_fit_improvement=avg_improvement,
                jobs_crossing_target_threshold=crossing,
            )
        )

    results.sort(key=lambda r: (r.solo_unlock_count, r.jobs_requiring_skill), reverse=True)
    return results[: cfg["top_n_skills_reported"]]
