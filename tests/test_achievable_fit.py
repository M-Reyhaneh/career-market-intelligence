from __future__ import annotations

from src.analysis.achievable_fit import compute_near_term_fit
from src.models.enums import RequirementType
from src.models.skill import JobSkillRequirement


def test_achievable_fit_at_least_current_fit(job_factory, minimal_candidate):
    job = job_factory(
        id="a1",
        requirements=[
            JobSkillRequirement(skill_id="python", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
            JobSkillRequirement(skill_id="docker", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
        ],
    )
    result = compute_near_term_fit(job, minimal_candidate)
    assert result is not None
    assert result.achievable_fit_high >= result.current_fit
    assert result.achievable_fit_low >= result.current_fit


def test_senior_role_flagged_as_unrealistic_blocker(job_factory, minimal_candidate):
    job = job_factory(id="a2", seniority="senior", experience_requirement_years=5)
    result = compute_near_term_fit(job, minimal_candidate)
    assert result is not None
    assert result.unrealistic_blockers  # at least one blocker string present


def test_multi_year_experience_requirement_is_a_blocker(job_factory, minimal_candidate):
    job = job_factory(id="a3", experience_requirement_years=4)
    result = compute_near_term_fit(job, minimal_candidate)
    assert result is not None
    assert any("year" in b.lower() for b in result.unrealistic_blockers)


def test_no_blocker_for_entry_level_role_with_learnable_gaps(job_factory, minimal_candidate):
    job = job_factory(
        id="a4",
        seniority="junior",
        experience_requirement_years=None,
        requirements=[JobSkillRequirement(skill_id="docker", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True)],
    )
    result = compute_near_term_fit(job, minimal_candidate)
    assert result is not None
    assert result.unrealistic_blockers == []


def test_near_term_fit_none_when_current_fit_unavailable(job_factory, minimal_candidate):
    from src.models.enums import DataCompleteness

    job = job_factory(id="a5", completeness=DataCompleteness.DISCOVERY_ONLY)
    assert compute_near_term_fit(job, minimal_candidate) is None


def test_key_assumptions_are_present_and_explicit(job_factory, minimal_candidate):
    job = job_factory(id="a6")
    result = compute_near_term_fit(job, minimal_candidate)
    assert result is not None
    assert len(result.key_assumptions) >= 1
