from __future__ import annotations

import json

import pytest

from src.config.settings import REPO_ROOT
from src.models.candidate import CandidateProfile
from src.models.enums import (
    ActivityStatus,
    DataCompleteness,
    DiscoveryMethod,
    Proficiency,
    RequirementType,
    WorkMode,
)
from src.models.job import DiscoveredJob, Job
from src.models.skill import CandidateSkill, JobSkillRequirement


@pytest.fixture
def sample_candidate() -> CandidateProfile:
    with open(REPO_ROOT / "data" / "sample" / "candidate_profile.json", "r", encoding="utf-8") as fh:
        return CandidateProfile(**json.load(fh))


@pytest.fixture
def minimal_candidate() -> CandidateProfile:
    return CandidateProfile(
        id="test_candidate",
        skills=[
            CandidateSkill(skill_id="python", proficiency=Proficiency.ADVANCED),
            CandidateSkill(skill_id="sql", proficiency=Proficiency.BASIC),
            CandidateSkill(skill_id="machine_learning", proficiency=Proficiency.PROFICIENT),
        ],
        domain_strengths=["bioinformatics"],
    )


def make_discovered_job(**overrides) -> DiscoveredJob:
    defaults = dict(
        id="test_job_1",
        source="jobinja",
        source_url="https://jobinja.ir/x",
        title="Data Scientist",
        company="Test Co",
        location="Tehran, Iran",
        snippet="Python, SQL, machine learning required.",
        discovery_method=DiscoveryMethod.FIXTURE,
    )
    defaults.update(overrides)
    return DiscoveredJob(**defaults)


def make_job(**overrides) -> Job:
    requirements = overrides.pop("requirements", [
        JobSkillRequirement(skill_id="python", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
        JobSkillRequirement(skill_id="sql", requirement_type=RequirementType.REQUIRED, is_hard_requirement=True),
        JobSkillRequirement(skill_id="machine_learning", requirement_type=RequirementType.REQUIRED),
        JobSkillRequirement(skill_id="power_bi", requirement_type=RequirementType.PREFERRED),
    ])
    defaults = dict(
        id="test_job_1",
        source="jobinja",
        source_url="https://jobinja.ir/x",
        title="Data Scientist",
        company="Test Co",
        location="Tehran, Iran",
        snippet="Python, SQL, machine learning required.",
        discovery_method=DiscoveryMethod.FIXTURE,
        completeness=DataCompleteness.SUBSTANTIALLY_ENRICHED,
        activity_status=ActivityStatus.CONFIRMED_ACTIVE,
        work_mode=WorkMode.HYBRID,
        domain="data science",
        requirements=requirements,
    )
    defaults.update(overrides)
    return Job(**defaults)


@pytest.fixture
def job_factory():
    return make_job


@pytest.fixture
def discovered_job_factory():
    return make_discovered_job
