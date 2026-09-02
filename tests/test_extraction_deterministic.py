from __future__ import annotations

from src.extraction.deterministic import (
    extract_education_requirement,
    extract_experience_years,
    extract_requirements_from_text,
    infer_seniority,
    infer_work_mode,
)
from src.models.enums import RequirementType, WorkMode

# Synthetic text modeled after real full-page extraction shapes observed
# during the real-market enrichment pilot (see PROJECT_STATUS.md /
# docs/data-quality.md) — bare headers with no colon, "Required
# Skills"/"Preferred/Optional Skills" phrasing, and Persian section labels
# beyond the original "نیازمندی‌های الزامی:". Fabricated for tests, not
# copied from any real posting.
BARE_HEADER_TEXT = """We are hiring a Machine Learning Engineer.

Job Description
FooCorp builds cutting-edge Computer Vision and Kubernetes-based platforms for enterprise clients worldwide.

Requirements
Strong knowledge of Python and scikit-learn.
Experience with SQL.

Preferred/Optional Skills
Experience with Docker is a plus.
"""

PERSIAN_MULTI_HEADER_TEXT = """شرکت نمونه به دنبال متخصص هوش مصنوعی است.

مهارت‌های الزامی:
تسلط به Python.
آشنایی با Power BI.

مهارت‌های امتیازی:
تجربه با Docker مزیت محسوب می‌شود.
"""

FREE_FLOATING_CUE_TEXT = "این شرکت به دنبال فردی است. تسلط به SQL برای این نقش ضروری است. آشنایی با Tableau ترجیحاً مورد نیاز است."

EXPERIENCE_RANGE_TEXT = "حداقل سابقه کار\nسه تا شش سال"
EXPERIENCE_UPPER_BOUND_ONLY_TEXT = "حداقل سابقه کار\nکمتر از سه سال"
EXPERIENCE_DASH_COLLAPSE_TEXT = "Location: On-site | Employment Type: Full-time | Experience: 24 years"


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


# --- Real-postings-shaped extraction (bare headers, neutral boundaries) ---


def test_bare_requirements_header_with_no_colon_is_recognized():
    reqs = extract_requirements_from_text(BARE_HEADER_TEXT)
    required_ids = {r.skill_id for r in reqs if r.requirement_type == RequirementType.REQUIRED}
    preferred_ids = {r.skill_id for r in reqs if r.requirement_type == RequirementType.PREFERRED}
    assert {"python", "scikit_learn", "sql"} <= required_ids
    assert "docker" in preferred_ids


def test_job_description_boundary_prevents_marketing_prose_leaking_into_requirements():
    """The 'Job Description' company-blurb line ('Computer Vision and
    Kubernetes-based platforms') sits between the bare 'Requirements'
    header and the real requirement bullets — it must never be read as
    part of the requirements list.
    """
    reqs = extract_requirements_from_text(BARE_HEADER_TEXT)
    matched_ids = {r.skill_id for r in reqs}
    assert "computer_vision" not in matched_ids
    assert "kubernetes" not in matched_ids


# --- Persian required/preferred phrase vocabulary ---


def test_persian_required_and_preferred_headers_beyond_the_original_pair():
    reqs = extract_requirements_from_text(PERSIAN_MULTI_HEADER_TEXT)
    required_ids = {r.skill_id for r in reqs if r.requirement_type == RequirementType.REQUIRED}
    preferred_ids = {r.skill_id for r in reqs if r.requirement_type == RequirementType.PREFERRED}
    assert "python" in required_ids
    assert "docker" in preferred_ids


def test_line_level_cue_overrides_enclosing_section_default():
    """'آشنایی با Power BI' ('familiarity with') sits inside the
    'مهارت‌های الزامی' (required-skills) section, but its own wording is a
    PREFERRED cue — the line's own wording must win over the section
    default, per this milestone's required-vs-preferred phrase rules.
    """
    reqs = extract_requirements_from_text(PERSIAN_MULTI_HEADER_TEXT)
    power_bi_req = next(r for r in reqs if r.skill_id == "power_bi")
    assert power_bi_req.requirement_type == RequirementType.PREFERRED
    assert power_bi_req.is_hard_requirement is False

    python_req = next(r for r in reqs if r.skill_id == "python")
    assert python_req.requirement_type == RequirementType.REQUIRED


def test_free_floating_cues_without_any_section_header():
    """No 'Required:'/'مهارت‌های الزامی' header at all — only inline
    Persian cue phrases ('ضروری است' / 'ترجیحاً') — must still yield
    evidence-based rows, per this milestone's ask to recognize cue
    phrases wherever they appear, not just under a recognized header.
    """
    reqs = extract_requirements_from_text(FREE_FLOATING_CUE_TEXT)
    by_skill = {r.skill_id: r for r in reqs}
    assert by_skill["sql"].requirement_type == RequirementType.REQUIRED
    assert by_skill["tableau"].requirement_type == RequirementType.PREFERRED
    # Free-floating (no recognized section) evidence is real but weaker.
    assert by_skill["sql"].confidence < 0.75


def test_never_invents_required_level_even_with_explicit_cues():
    reqs = extract_requirements_from_text(PERSIAN_MULTI_HEADER_TEXT) + extract_requirements_from_text(
        FREE_FLOATING_CUE_TEXT
    )
    assert all(r.required_level is None for r in reqs)


# --- Experience extraction: Persian word-numbers, ambiguous bounds, sanity cap ---


def test_persian_word_number_experience_range_takes_lower_bound():
    assert extract_experience_years(EXPERIENCE_RANGE_TEXT) == 3.0


def test_persian_upper_bound_only_experience_is_not_invented_as_a_minimum():
    # "کمتر از سه سال" ("less than three years") is an upper bound, not a
    # stated minimum — must not be reported as if the ad required 3 years.
    assert extract_experience_years(EXPERIENCE_UPPER_BOUND_ONLY_TEXT) is None


def test_dash_collapsed_experience_range_is_rejected_not_reported():
    # A real full-page extraction was observed to flatten "2-4 years" into
    # "24 years" when the source's en-dash didn't survive extraction — an
    # implausibly high value must be refused, never reported at face value.
    assert extract_experience_years(EXPERIENCE_DASH_COLLAPSE_TEXT) is None


def test_plausible_digit_experience_still_extracted_normally():
    assert extract_experience_years("Experience: 4 years required.") == 4.0
