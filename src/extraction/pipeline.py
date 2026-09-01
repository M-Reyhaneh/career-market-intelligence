"""Turns a DiscoveredJob (+ optional enriched full text) into a `Job`.

Deterministic-only by default (src/extraction/deterministic.py). LLM
extraction (src/extraction/llm_extraction.py) is a distinct, optional,
budget-guarded second pass — never required for the offline pipeline to
produce a complete, usable `Job`.
"""
from __future__ import annotations

from src.extraction.deterministic import (
    extract_education_requirement,
    extract_experience_years,
    extract_requirements_from_text,
    extract_responsibilities_summary,
    infer_seniority,
    infer_work_mode,
)
from src.models.job import DiscoveredJob, Job
from src.normalization.skills import get_skill_taxonomy
from src.scoring.completeness import infer_completeness
from src.scoring.families import classify_job_career_families

_MIN_SKILLS_FOR_PARTIALLY_ENRICHED_SNIPPET = 2


def _domain_from_families(job_id: str, title: str, text_for_skills: str) -> str:
    families = classify_job_career_families(job_id, title, text_for_skills)
    if not families:
        return ""
    primary = next((f for f in families if f.is_primary), families[0])
    return primary.family_id.replace("_", " ")


def enrich_job(discovered: DiscoveredJob, full_text: str | None = None) -> Job:
    """Build a `Job` from a `DiscoveredJob`, optionally applying deterministic
    extraction over `full_text` when an enrichment source provided it.
    """
    base = discovered.model_dump()

    if full_text:
        requirements = extract_requirements_from_text(full_text)
        job = Job(
            **base,
            requirements=requirements,
            experience_requirement_years=extract_experience_years(full_text),
            education_requirement=extract_education_requirement(full_text),
            responsibilities_summary=extract_responsibilities_summary(full_text),
            seniority=infer_seniority(discovered.title, full_text),
            work_mode=infer_work_mode(discovered.location, full_text),
            full_text=full_text,
            enrichment_sources=["fixture_full_text_extraction"],
        )
        job.completeness = infer_completeness(
            has_snippet=bool(discovered.snippet),
            has_full_text=True,
            requirement_count=len(requirements),
            is_llm_extracted=False,
        )
    else:
        mentioned = get_skill_taxonomy().find_skills_in_text(f"{discovered.title} {discovered.snippet}")
        job = Job(
            **base,
            seniority=infer_seniority(discovered.title),
            work_mode=infer_work_mode(discovered.location),
        )
        job.completeness = infer_completeness(
            has_snippet=bool(discovered.snippet) and len(mentioned) >= _MIN_SKILLS_FOR_PARTIALLY_ENRICHED_SNIPPET,
            has_full_text=False,
            requirement_count=0,
            is_llm_extracted=False,
        )

    text_for_skills = f"{discovered.title} {discovered.snippet} {job.full_text}"
    job.domain = _domain_from_families(discovered.id, discovered.title, text_for_skills)
    job.normalized_title = discovered.title.strip()
    return job
