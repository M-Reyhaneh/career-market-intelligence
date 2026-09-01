from __future__ import annotations

from src.extraction.deterministic import (
    extract_education_requirement,
    extract_experience_years,
    extract_requirements_from_text,
    infer_seniority,
    infer_work_mode,
)
from src.models.enums import RequirementType, WorkMode


PERSIAN_TEXT = """شرکت نمونه به دنبال متخصص است.

نیازمندی‌های الزامی: Python، یادگیری ماشین، SQL.
مزیت محسوب می‌شود: Power BI، Docker.
سابقه کار: حداقل ۲ سال.
تحصیلات: کارشناسی ارشد."""

ENGLISH_TEXT = """We are hiring.

Required: Python, SQL, scikit-learn.
Preferred: Docker, FastAPI.
Experience: 3+ years professional experience.
Education: Bachelor's degree in Computer Science or related field."""


def test_extracts_required_and_preferred_skills_english():
    reqs = extract_requirements_from_text(ENGLISH_TEXT)
    required_ids = {r.skill_id for r in reqs if r.requirement_type == RequirementType.REQUIRED}
    preferred_ids = {r.skill_id for r in reqs if r.requirement_type == RequirementType.PREFERRED}
    assert {"python", "sql", "scikit_learn"} <= required_ids
    assert {"docker", "fastapi"} <= preferred_ids


def test_extracts_required_and_preferred_skills_persian():
    reqs = extract_requirements_from_text(PERSIAN_TEXT)
    required_ids = {r.skill_id for r in reqs if r.requirement_type == RequirementType.REQUIRED}
    preferred_ids = {r.skill_id for r in reqs if r.requirement_type == RequirementType.PREFERRED}
    assert {"python", "machine_learning", "sql"} <= required_ids
    assert {"power_bi", "docker"} <= preferred_ids


def test_required_section_marks_hard_requirement():
    reqs = extract_requirements_from_text(ENGLISH_TEXT)
    python_req = next(r for r in reqs if r.skill_id == "python")
    assert python_req.is_hard_requirement is True
    docker_req = next(r for r in reqs if r.skill_id == "docker")
    assert docker_req.is_hard_requirement is False


def test_never_invents_required_level():
    reqs = extract_requirements_from_text(ENGLISH_TEXT)
    assert all(r.required_level is None for r in reqs)


def test_extracts_experience_years_english():
    assert extract_experience_years(ENGLISH_TEXT) == 3.0


def test_extracts_experience_years_persian():
    assert extract_experience_years(PERSIAN_TEXT) == 2.0


def test_extracts_education_requirement():
    edu = extract_education_requirement(ENGLISH_TEXT)
    assert "bachelor" in edu.lower()


def test_no_markers_returns_no_requirements():
    assert extract_requirements_from_text("Just a plain sentence with no structure.") == []
    assert extract_experience_years("Just a plain sentence.") is None


def test_infer_seniority_from_title():
    assert infer_seniority("Senior Machine Learning Engineer") == "senior"
    assert infer_seniority("Junior Data Analyst") == "junior"
    assert infer_seniority("Data Scientist") == "unspecified"


def test_infer_work_mode():
    assert infer_work_mode("Remote / Iran") == WorkMode.REMOTE
    assert infer_work_mode("Tehran, Iran (Hybrid)") == WorkMode.HYBRID
    assert infer_work_mode("Tehran, Iran") == WorkMode.ONSITE
    assert infer_work_mode("") == WorkMode.UNKNOWN
