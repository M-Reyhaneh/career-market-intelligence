"""Career-family taxonomy loading and job classification.

A job can belong to more than one family (see models.career.JobCareerFamily,
many-to-many). Classification is a deterministic keyword/skill-overlap
heuristic — explainable and cheap, with `classification_method` recorded so
a future LLM-based classifier could be swapped in without changing the
interface.
"""
from __future__ import annotations

from functools import lru_cache

from src.config.settings import load_career_families_config
from src.models.career import CareerFamily, JobCareerFamily
from src.normalization.skills import get_skill_taxonomy
from src.normalization.text import normalize_text

# A family needs at least this much combined evidence to be attached to a job.
MIN_CONFIDENCE_TO_ATTACH = 0.15
TITLE_KEYWORD_WEIGHT = 0.65
SKILL_HINT_WEIGHT = 0.35


class CareerFamilyTaxonomy:
    def __init__(self, families: list[CareerFamily]):
        self.families: dict[str, CareerFamily] = {f.id: f for f in families}

    def all(self) -> list[CareerFamily]:
        return list(self.families.values())

    def get(self, family_id: str) -> CareerFamily | None:
        return self.families.get(family_id)


@lru_cache(maxsize=1)
def get_career_family_taxonomy() -> CareerFamilyTaxonomy:
    raw = load_career_families_config()
    families = [
        CareerFamily(
            id=item["id"],
            name=item["name"],
            description=item.get("description", ""),
            title_keywords=item.get("title_keywords", []),
            skill_hints=item.get("skill_hints", []),
        )
        for item in raw
    ]
    return CareerFamilyTaxonomy(families)


def _title_keyword_score(title_norm: str, family: CareerFamily) -> tuple[float, bool]:
    if not title_norm:
        return 0.0, False
    for kw in family.title_keywords:
        kw_norm = normalize_text(kw)
        if kw_norm and kw_norm in title_norm:
            return 1.0, True
    return 0.0, False


def _skill_hint_score(mentioned_skills: set[str], family: CareerFamily) -> float:
    if not family.skill_hints:
        return 0.0
    overlap = len(set(family.skill_hints) & mentioned_skills)
    return min(1.0, overlap / max(1, len(family.skill_hints)))


def classify_job_career_families(
    job_id: str,
    title: str,
    text_for_skills: str,
) -> list[JobCareerFamily]:
    """Classify a job into 0+ career families.

    `title` drives keyword matching; `text_for_skills` (title + snippet +
    any enriched text) drives the skill-hint overlap signal via the shared
    skill taxonomy — reusing the same alias/normalization logic used
    everywhere else rather than re-implementing keyword matching here.
    """
    taxonomy = get_career_family_taxonomy()
    title_norm = normalize_text(title)
    mentioned_skills = get_skill_taxonomy().find_skills_in_text(text_for_skills)

    scored: list[tuple[str, float]] = []
    for family in taxonomy.all():
        title_score, title_hit = _title_keyword_score(title_norm, family)
        skill_score = _skill_hint_score(mentioned_skills, family)
        confidence = TITLE_KEYWORD_WEIGHT * title_score + SKILL_HINT_WEIGHT * skill_score
        if confidence >= MIN_CONFIDENCE_TO_ATTACH:
            scored.append((family.id, round(confidence, 3)))

    if not scored:
        return []

    scored.sort(key=lambda x: x[1], reverse=True)
    primary_id = scored[0][0]

    return [
        JobCareerFamily(
            job_id=job_id,
            family_id=family_id,
            is_primary=(family_id == primary_id),
            confidence=confidence,
            classification_method="keyword_and_skill_hint_heuristic",
        )
        for family_id, confidence in scored
    ]
