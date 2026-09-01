from __future__ import annotations

from src.analysis.skill_gap import aggregate_skill_gaps
from src.models.enums import RequirementType
from src.models.skill import JobSkillRequirement


def test_missing_required_skill_is_aggregated(job_factory, minimal_candidate):
    job = job_factory(
        id="g1",
        requirements=[JobSkillRequirement(skill_id="docker", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True)],
    )
    gaps = aggregate_skill_gaps([job], minimal_candidate)
    docker_gap = next(g for g in gaps if g.skill_id == "docker")
    assert docker_gap.required_count == 1
    assert "g1" in docker_gap.example_job_ids


def test_known_skill_is_not_counted_as_gap(job_factory, minimal_candidate):
    job = job_factory(
        id="g2",
        requirements=[JobSkillRequirement(skill_id="python", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True)],
    )
    gaps = aggregate_skill_gaps([job], minimal_candidate)
    assert not any(g.skill_id == "python" for g in gaps)


def test_gap_frequency_aggregates_across_jobs(job_factory, minimal_candidate):
    jobs = [
        job_factory(id=f"g{i}", requirements=[JobSkillRequirement(skill_id="docker", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True)])
        for i in range(3)
    ]
    gaps = aggregate_skill_gaps(jobs, minimal_candidate)
    docker_gap = next(g for g in gaps if g.skill_id == "docker")
    assert docker_gap.required_count == 3
    assert docker_gap.total_jobs_considered == 3


def test_jobs_without_requirements_excluded_from_denominator(job_factory, minimal_candidate):
    with_reqs = job_factory(id="g5", requirements=[JobSkillRequirement(skill_id="docker", requirement_type=RequirementType.REQUIRED)])
    without_reqs = job_factory(id="g6", requirements=[])
    gaps = aggregate_skill_gaps([with_reqs, without_reqs], minimal_candidate)
    docker_gap = next(g for g in gaps if g.skill_id == "docker")
    assert docker_gap.total_jobs_considered == 1
