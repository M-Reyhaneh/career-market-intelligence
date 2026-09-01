from __future__ import annotations

from src.models.enums import DataCompleteness, Proficiency, RequirementType
from src.models.skill import CandidateSkill, JobSkillRequirement
from src.scoring.fit import compute_job_fit


def test_no_fit_for_discovery_only_job(job_factory, minimal_candidate):
    job = job_factory(completeness=DataCompleteness.DISCOVERY_ONLY)
    assert compute_job_fit(job, minimal_candidate) is None


def test_no_fit_when_no_requirements(job_factory, minimal_candidate):
    job = job_factory(completeness=DataCompleteness.SUBSTANTIALLY_ENRICHED, requirements=[])
    assert compute_job_fit(job, minimal_candidate) is None


def test_strong_match_scores_high(job_factory, minimal_candidate):
    job = job_factory(
        requirements=[
            JobSkillRequirement(skill_id="python", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
            JobSkillRequirement(skill_id="machine_learning", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
        ]
    )
    fit = compute_job_fit(job, minimal_candidate)
    assert fit is not None
    assert fit.total >= 70
    assert "python" in fit.matched_required_skills
    assert not fit.missing_required_skills


def test_missing_hard_requirement_is_a_blocker(job_factory, minimal_candidate):
    job = job_factory(
        requirements=[
            JobSkillRequirement(skill_id="kubernetes", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
        ]
    )
    fit = compute_job_fit(job, minimal_candidate)
    assert fit is not None
    assert "kubernetes" in fit.hard_blockers
    assert "kubernetes" in fit.missing_required_skills


def test_weak_proficiency_below_required_level_is_flagged(job_factory, minimal_candidate):
    # minimal_candidate has sql at BASIC; job requires ADVANCED.
    job = job_factory(
        requirements=[
            JobSkillRequirement(
                skill_id="sql",
                requirement_type=RequirementType.REQUIRED,
                required_level=Proficiency.ADVANCED,
                is_hard_requirement=False,
            ),
        ]
    )
    fit = compute_job_fit(job, minimal_candidate)
    assert fit is not None
    assert "sql" in fit.weak_proficiency_skills
    assert "sql" in fit.matched_required_skills  # present, just below the bar


def test_never_invents_required_level(job_factory, minimal_candidate):
    job = job_factory(
        requirements=[JobSkillRequirement(skill_id="python", requirement_type=RequirementType.REQUIRED)]
    )
    assert job.requirements[0].required_level is None
    fit = compute_job_fit(job, minimal_candidate)
    assert fit is not None
    # No required_level stated means any real proficiency counts fully.
    assert "python" not in fit.weak_proficiency_skills


def test_no_double_counting_required_and_preferred_components(job_factory, minimal_candidate):
    job = job_factory(
        requirements=[
            JobSkillRequirement(skill_id="python", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
            JobSkillRequirement(skill_id="python", requirement_type=RequirementType.PREFERRED),
        ]
    )
    fit = compute_job_fit(job, minimal_candidate)
    assert fit is not None
    assert fit.components.required_competencies == 100.0
    assert fit.components.preferred_competencies == 100.0


def test_component_scores_sum_to_total_within_rounding(job_factory, minimal_candidate):
    from src.config.settings import load_scoring_config

    job = job_factory()
    fit = compute_job_fit(job, minimal_candidate)
    assert fit is not None
    weights = load_scoring_config()["job_fit"]["weights"]
    comp = fit.components
    recomputed = (
        weights["required_competencies"] * comp.required_competencies
        + weights["preferred_competencies"] * comp.preferred_competencies
        + weights["experience_alignment"] * comp.experience_alignment
        + weights["education_alignment"] * comp.education_alignment
        + weights["domain_alignment"] * comp.domain_alignment
        + weights["location_work_mode"] * comp.location_work_mode
    )
    assert abs(recomputed - fit.total) < 0.1
