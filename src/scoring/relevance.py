"""Discovery Relevance Score.

Answers "is this discovered result relevant enough to investigate
further?" — deterministic, explainable, and completely separate from
Current Job Fit (src/scoring/fit.py). Every component is derived from
actual textual/structural evidence; `family_match` in particular is never
a constant — it comes from the same career-family classifier used
elsewhere (src/scoring/families.py).
"""
from __future__ import annotations

from src.config.settings import load_queries_config, load_scoring_config
from src.models.job import DiscoveredJob
from src.models.scoring import DiscoveryRelevanceScore
from src.normalization.skills import get_skill_taxonomy
from src.normalization.text import normalize_text
from src.scoring.families import classify_job_career_families

_KNOWN_SOURCE_IDS: set[str] | None = None


def _known_source_ids() -> set[str]:
    global _KNOWN_SOURCE_IDS
    if _KNOWN_SOURCE_IDS is None:
        cfg = load_queries_config()
        _KNOWN_SOURCE_IDS = {s["id"] for s in cfg.get("sources", [])}
    return _KNOWN_SOURCE_IDS


def _title_relevance(title_norm: str, mentioned_skill_count: int) -> float:
    if not title_norm:
        return 0.0
    # A title mentioning at least one known skill/technology term reads as
    # a real technical role; more mentions (senior/etc qualifiers aside)
    # push it higher, capped.
    if mentioned_skill_count == 0:
        return 20.0
    return min(100.0, 55.0 + 15.0 * mentioned_skill_count)


def _family_match(job_id: str, title: str, text_for_skills: str) -> tuple[float, list[str]]:
    families = classify_job_career_families(job_id, title, text_for_skills)
    if not families:
        return 0.0, []
    best = max(f.confidence for f in families)
    matched_ids = [f.family_id for f in families]
    return round(best * 100, 2), matched_ids


def _skill_keyword_overlap(mentioned_skill_ids: set[str]) -> float:
    return min(100.0, 20.0 * len(mentioned_skill_ids))


def _domain_relevance(source_id: str) -> float:
    return 100.0 if source_id in _known_source_ids() else 55.0


def _location_relevance(location: str, target_locations: list[str]) -> float:
    loc_norm = normalize_text(location)
    if not loc_norm:
        return 50.0  # unknown location: neutral, not penalized
    targets_norm = {normalize_text(t) for t in target_locations}
    if any(t in loc_norm for t in targets_norm if t):
        return 100.0
    return 20.0


def score_discovery_relevance(job: DiscoveredJob) -> DiscoveryRelevanceScore:
    cfg = load_scoring_config()["discovery_relevance"]
    weights = cfg["weights"]

    text_for_skills = f"{job.title} {job.snippet}"
    mentioned_skills = get_skill_taxonomy().find_skills_in_text(text_for_skills)
    title_norm = normalize_text(job.title)

    title_score = _title_relevance(title_norm, len(get_skill_taxonomy().find_skills_in_text(job.title)))
    family_score, matched_family_ids = _family_match(job.id, job.title, text_for_skills)
    skill_score = _skill_keyword_overlap(mentioned_skills)
    domain_score = _domain_relevance(job.source)
    location_score = _location_relevance(job.location, cfg["target_locations"])

    combined_norm = normalize_text(text_for_skills)
    negative_terms_matched = [
        term for term in cfg["negative_terms"] if normalize_text(term) and normalize_text(term) in combined_norm
    ]
    penalty = min(cfg["max_negative_penalty"], cfg["negative_terms_penalty"] * len(negative_terms_matched))

    total = (
        weights["title_relevance"] * title_score
        + weights["family_match"] * family_score
        + weights["skill_keyword_overlap"] * skill_score
        + weights["domain_relevance"] * domain_score
        + weights["location_relevance"] * location_score
    )
    total = max(0.0, min(100.0, total - penalty))

    explanation = (
        f"title={title_score:.0f}, family={family_score:.0f} ({','.join(matched_family_ids) or 'none'}), "
        f"skills={skill_score:.0f} ({len(mentioned_skills)} matched), domain={domain_score:.0f}, "
        f"location={location_score:.0f}"
        + (f", penalty=-{penalty:.0f} ({','.join(negative_terms_matched)})" if negative_terms_matched else "")
    )

    return DiscoveryRelevanceScore(
        job_id=job.id,
        total=round(total, 2),
        title_relevance=title_score,
        family_match=family_score,
        skill_keyword_overlap=skill_score,
        domain_relevance=domain_score,
        location_relevance=location_score,
        negative_terms_matched=negative_terms_matched,
        matched_family_ids=matched_family_ids,
        matched_skill_ids=sorted(mentioned_skills),
        explanation=explanation,
    )
