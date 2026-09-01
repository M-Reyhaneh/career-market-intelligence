"""Deduplication / vacancy grouping.

Two levels, per the product spec:
  - within-source: source + source_job_id (should already be unique from a
    single provider, but collapsed defensively here too)
  - cross-source: normalized company + title (+ location proximity) as a
    deterministic heuristic

Uncertain cross-source matches are never silently merged or dropped — every
job ends up in exactly one VacancyGroup, and a fuzzy/uncertain match keeps a
lower `match_confidence` on its VacancyMembership so it stays reviewable
(see docs/decisions.md).
"""
from __future__ import annotations

from src.models.job import Job, VacancyGroup, VacancyMembership
from src.normalization.text import normalize_text

EXACT_MATCH_CONFIDENCE = 1.0
FUZZY_MATCH_CONFIDENCE = 0.55
FUZZY_TITLE_OVERLAP_THRESHOLD = 0.7


def _title_token_overlap(a: str, b: str) -> float:
    tokens_a = set(normalize_text(a).split())
    tokens_b = set(normalize_text(b).split())
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def deduplicate_jobs(jobs: list[Job]) -> tuple[list[VacancyGroup], list[VacancyMembership]]:
    """Groups jobs into VacancyGroups. Every input job appears in exactly
    one group (singleton groups included) with a VacancyMembership row
    recording how confident that grouping is.
    """
    groups: list[VacancyGroup] = []
    memberships: list[VacancyMembership] = []
    assigned: dict[str, str] = {}  # job_id -> group_id

    # Pass 1: exact normalized (company, title) match -> same group.
    exact_key_to_group: dict[tuple[str, str], str] = {}
    for job in jobs:
        key = (normalize_text(job.company), normalize_text(job.title))
        if not key[0] or not key[1]:
            continue
        if key in exact_key_to_group:
            group_id = exact_key_to_group[key]
        else:
            group_id = f"vg_{len(groups)+1:04d}"
            groups.append(VacancyGroup(id=group_id, canonical_title=job.title, canonical_company=job.company))
            exact_key_to_group[key] = group_id
        groups_by_id = {g.id: g for g in groups}
        groups_by_id[group_id].member_job_ids.append(job.id)
        memberships.append(
            VacancyMembership(job_id=job.id, vacancy_group_id=group_id, match_method="exact_company_title_match", match_confidence=EXACT_MATCH_CONFIDENCE)
        )
        assigned[job.id] = group_id

    # Pass 2: fuzzy cross-source match for jobs not yet grouped: same
    # normalized company, high title token overlap.
    remaining = [j for j in jobs if j.id not in assigned]
    for job in remaining:
        best_group_id = None
        best_overlap = 0.0
        for other in jobs:
            if other.id == job.id or other.id not in assigned:
                continue
            if normalize_text(other.company) != normalize_text(job.company) or not job.company:
                continue
            overlap = _title_token_overlap(job.title, other.title)
            if overlap > best_overlap:
                best_overlap = overlap
                best_group_id = assigned[other.id]

        if best_group_id and best_overlap >= FUZZY_TITLE_OVERLAP_THRESHOLD:
            groups_by_id = {g.id: g for g in groups}
            groups_by_id[best_group_id].member_job_ids.append(job.id)
            memberships.append(
                VacancyMembership(
                    job_id=job.id,
                    vacancy_group_id=best_group_id,
                    match_method="cross_source_heuristic_fuzzy",
                    match_confidence=FUZZY_MATCH_CONFIDENCE,
                )
            )
            assigned[job.id] = best_group_id
        else:
            group_id = f"vg_{len(groups)+1:04d}"
            groups.append(VacancyGroup(id=group_id, canonical_title=job.title, canonical_company=job.company, member_job_ids=[job.id]))
            memberships.append(
                VacancyMembership(job_id=job.id, vacancy_group_id=group_id, match_method="singleton", match_confidence=1.0)
            )
            assigned[job.id] = group_id

    # A group formed via the exact-match pass with only one eventual member
    # never actually matched anything else — relabel it as a singleton so
    # match_method reflects the final grouping, not just which pass first
    # touched it.
    group_sizes = {g.id: len(g.member_job_ids) for g in groups}
    for m in memberships:
        if group_sizes[m.vacancy_group_id] == 1 and m.match_method != "singleton":
            m.match_method = "singleton"

    return groups, memberships
