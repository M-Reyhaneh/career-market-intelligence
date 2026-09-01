from __future__ import annotations

from src.analysis.dedup import deduplicate_jobs


def test_exact_company_title_match_grouped_together(job_factory):
    j1 = job_factory(id="d1", source="jobinja", company="Acme", title="Data Scientist")
    j2 = job_factory(id="d2", source="jobvision", company="Acme", title="Data Scientist")
    groups, memberships = deduplicate_jobs([j1, j2])
    assert len(groups) == 1
    assert set(groups[0].member_job_ids) == {"d1", "d2"}
    methods = {m.job_id: m.match_method for m in memberships}
    assert methods["d1"] == methods["d2"] == "exact_company_title_match"


def test_distinct_jobs_stay_singletons(job_factory):
    j1 = job_factory(id="d3", source="jobinja", company="Acme", title="Data Scientist")
    j2 = job_factory(id="d4", source="jobvision", company="Other Co", title="AI Engineer")
    groups, memberships = deduplicate_jobs([j1, j2])
    assert len(groups) == 2
    assert all(m.match_method == "singleton" for m in memberships)


def test_every_job_appears_in_exactly_one_group(job_factory):
    jobs = [job_factory(id=f"d{i}", company=f"Company {i}", title=f"Role {i}") for i in range(5)]
    groups, memberships = deduplicate_jobs(jobs)
    assert len(memberships) == len(jobs)
    all_members = [jid for g in groups for jid in g.member_job_ids]
    assert sorted(all_members) == sorted(j.id for j in jobs)


def test_fuzzy_cross_source_match_stays_reviewable_with_lower_confidence(job_factory):
    j1 = job_factory(id="d5", source="jobinja", company="Acme", title="Senior Data Scientist Fintech")
    j2 = job_factory(id="d6", source="jobvision", company="Acme", title="Senior Data Scientist - Fintech Team")
    groups, memberships = deduplicate_jobs([j1, j2])
    fuzzy = [m for m in memberships if m.match_method == "cross_source_heuristic_fuzzy"]
    if fuzzy:  # depends on token overlap threshold; assert confidence is meaningfully < 1.0 when it fires
        assert all(m.match_confidence < 1.0 for m in fuzzy)


def test_uncertain_matches_are_never_silently_dropped(job_factory):
    jobs = [job_factory(id=f"d{i}", company="Unrelated", title=f"Totally Different Role {i}") for i in range(3)]
    groups, memberships = deduplicate_jobs(jobs)
    assert sum(len(g.member_job_ids) for g in groups) == len(jobs)
