from __future__ import annotations

from src.analysis.skill_unlock import simulate_skill_unlock
from src.models.enums import RequirementType
from src.models.skill import JobSkillRequirement


def test_unlock_crosses_threshold_for_near_miss_job(job_factory, minimal_candidate):
    # Candidate already matches python + machine_learning; only docker is missing.
    # Closing that single required gap should push this job over the fit threshold.
    job = job_factory(
        id="u1",
        # Explicit experience requirement the candidate (0 years) can't meet
        # keeps baseline fit below the unlock threshold, so this test can
        # observe docker genuinely crossing it rather than starting above it.
        experience_requirement_years=2,
        requirements=[
            JobSkillRequirement(skill_id="python", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
            JobSkillRequirement(skill_id="machine_learning", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
            JobSkillRequirement(skill_id="docker", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
        ],
    )
    results = simulate_skill_unlock([job], minimal_candidate, ["docker"])
    docker_result = next(r for r in results if r.skill_id == "docker")
    assert docker_result.jobs_requiring_skill == 1
    assert docker_result.solo_unlock_count == 1
    assert docker_result.average_fit_improvement > 0


def test_unlock_result_for_skill_no_job_requires(job_factory, minimal_candidate):
    job = job_factory(id="u2")
    results = simulate_skill_unlock([job], minimal_candidate, ["kubernetes"])
    k8s_result = next(r for r in results if r.skill_id == "kubernetes")
    assert k8s_result.jobs_requiring_skill == 0
    assert k8s_result.solo_unlock_count == 0


def test_unlock_is_a_simulation_not_mutating_original_candidate(job_factory, minimal_candidate):
    job = job_factory(id="u3", requirements=[JobSkillRequirement(skill_id="docker", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True)])
    original_skill_ids = minimal_candidate.skill_ids()
    simulate_skill_unlock([job], minimal_candidate, ["docker"])
    assert minimal_candidate.skill_ids() == original_skill_ids  # unchanged
