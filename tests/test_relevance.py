from __future__ import annotations

from src.scoring.relevance import score_discovery_relevance


def test_relevant_technical_job_scores_high(discovered_job_factory):
    job = discovered_job_factory(
        id="r1",
        title="Data Scientist",
        source="jobinja",
        location="Tehran, Iran",
        snippet="Python, SQL, machine learning, statistics required.",
    )
    score = score_discovery_relevance(job)
    assert score.total >= 60
    assert score.matched_skill_ids  # explainable, non-empty evidence


def test_irrelevant_job_scores_low(discovered_job_factory):
    job = discovered_job_factory(
        id="r2",
        title="استخدام ویزیتور حضوری فروش",
        source="jobvision",
        location="Isfahan, Iran",
        snippet="استخدام ویزیتور حضوری جهت فروش محصولات. نیاز به موتور سیکلت.",
    )
    score = score_discovery_relevance(job)
    assert score.total < 40
    assert score.negative_terms_matched


def test_relevance_score_has_component_breakdown(discovered_job_factory):
    job = discovered_job_factory(id="r3")
    score = score_discovery_relevance(job)
    assert score.title_relevance is not None
    assert score.family_match is not None
    assert score.skill_keyword_overlap is not None
    assert score.domain_relevance is not None
    assert score.location_relevance is not None
    assert score.explanation


def test_known_source_domain_scores_higher_than_unknown(discovered_job_factory):
    known = discovered_job_factory(id="r4", source="jobinja")
    unknown = discovered_job_factory(id="r5", source="some_unknown_board")
    known_score = score_discovery_relevance(known)
    unknown_score = score_discovery_relevance(unknown)
    assert known_score.domain_relevance > unknown_score.domain_relevance


def test_family_match_component_reflects_real_evidence_not_constant(discovered_job_factory):
    strong = discovered_job_factory(id="r6", title="Data Scientist", snippet="Python, SQL, machine learning")
    weak = discovered_job_factory(id="r7", title="Random Title", snippet="nothing technical here")
    strong_score = score_discovery_relevance(strong)
    weak_score = score_discovery_relevance(weak)
    assert strong_score.family_match > weak_score.family_match
