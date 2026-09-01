"""Skill Gap aggregation.

For jobs with sufficient requirement data (i.e. at least one structured
`JobSkillRequirement` — see src/scoring/fit.py's completeness guard),
identifies missing required/preferred skills and aggregates them across
jobs, tagging each with the career families it recurs in.
"""
from __future__ import annotations

from collections import defaultdict

from src.models.analysis import SkillGapEntry
from src.models.candidate import CandidateProfile
from src.models.enums import Proficiency, RequirementType
from src.models.job import Job
from src.scoring.families import classify_job_career_families

MAX_EXAMPLE_JOBS = 5


def _eligible_jobs(jobs: list[Job]) -> list[Job]:
    return [j for j in jobs if j.requirements]


def aggregate_skill_gaps(jobs: list[Job], candidate: CandidateProfile) -> list[SkillGapEntry]:
    eligible = _eligible_jobs(jobs)
    total_considered = len(eligible)

    required_counts: dict[str, int] = defaultdict(int)
    preferred_counts: dict[str, int] = defaultdict(int)
    families_by_skill: dict[str, set[str]] = defaultdict(set)
    examples_by_skill: dict[str, list[str]] = defaultdict(list)

    for job in eligible:
        job_families = [
            f.family_id
            for f in classify_job_career_families(job.id, job.title, f"{job.title} {job.snippet} {job.full_text}")
        ]
        for req in job.requirements:
            candidate_prof = candidate.proficiency_for(req.skill_id)
            is_missing = candidate_prof is None or candidate_prof == Proficiency.NONE
            if not is_missing:
                continue

            if req.requirement_type == RequirementType.REQUIRED:
                required_counts[req.skill_id] += 1
            elif req.requirement_type == RequirementType.PREFERRED:
                preferred_counts[req.skill_id] += 1
            else:
                continue

            families_by_skill[req.skill_id].update(job_families)
            if len(examples_by_skill[req.skill_id]) < MAX_EXAMPLE_JOBS:
                examples_by_skill[req.skill_id].append(job.id)

    all_skill_ids = set(required_counts) | set(preferred_counts)
    entries = [
        SkillGapEntry(
            skill_id=skill_id,
            required_count=required_counts.get(skill_id, 0),
            preferred_count=preferred_counts.get(skill_id, 0),
            total_jobs_considered=total_considered,
            career_family_ids=sorted(families_by_skill.get(skill_id, set())),
            example_job_ids=examples_by_skill.get(skill_id, []),
        )
        for skill_id in all_skill_ids
    ]
    entries.sort(key=lambda e: (e.required_count, e.frequency), reverse=True)
    return entries
